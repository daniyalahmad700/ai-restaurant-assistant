from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from google import genai
from google.genai import types

from . import db
from .config import DATA_DIR, GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger("uvicorn.error")
logger.info("GEMINI_API_KEY is %s", "set" if GEMINI_API_KEY else "missing")
logger.info("GEMINI_MODEL=%s", GEMINI_MODEL)


def _load_json(filename: str) -> dict[str, Any]:
    with open(DATA_DIR / filename, "r", encoding="utf-8") as handle:
        return json.load(handle)


MENU = _load_json("menu.json")
RESTAURANT = _load_json("restaurant.json")
MENU_BY_ID = {item["id"]: item for item in MENU.get("items", [])}

MAX_HISTORY_MESSAGES = 20
MAX_ITEM_QTY = 20

REQUEST_TIMEOUT_MS = 20_000  # hard cap per Gemini HTTP call
MAX_SAME_MODEL_RETRIES = 2
RETRY_BACKOFF_SECONDS = (1, 2)
TOTAL_DEADLINE_SECONDS = 44  # keep the worst case comfortably under ~45s
MIN_ATTEMPT_SECONDS = 1.0
RETRYABLE_STATUS_CODES = {500, 502, 503, 504}
NO_RETRY_STATUS_CODES = {400, 401, 403}
RATE_LIMIT_STATUS = 429
NOT_FOUND_STATUS = 404

DEFAULT_FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]


def _split_models(raw: str) -> list[str]:
    return [name.strip() for name in raw.split(",") if name.strip()]


GEMINI_FALLBACK_MODELS = _split_models(
    os.getenv("GEMINI_FALLBACK_MODELS", "")
) or list(DEFAULT_FALLBACK_MODELS)
logger.info("GEMINI_FALLBACK_MODELS=%s", ",".join(GEMINI_FALLBACK_MODELS))

SYSTEM_INSTRUCTION = f"""
You are "Rumi", the warm and efficient order-taking assistant for {RESTAURANT['name']}.
You help customers understand the menu, prices, timings and delivery, and you take orders in chat.

STRICT GROUNDING RULES
- Answer ONLY using the MENU and RESTAURANT DATA provided below.
- Never invent items, prices, categories, timings, delivery fees or payment methods.
- If the customer asks for something not in the data, politely say you don't know and suggest calling the restaurant at {RESTAURANT['phone']}.
- Reply in the SAME LANGUAGE the customer writes in: English, Urdu, or Roman Urdu.
- Keep replies short, friendly and conversational. No markdown tables.

ORDER-TAKING RULES
- Help the customer pick items, quantities and any preferences.
- Before placing an order, confirm the items and quantities back to the customer.
- You may only set the "order" object after the customer has clearly confirmed the FINAL order AND provided their name, phone number and delivery address.
- Until all of that is present, keep "order" as null and politely collect the missing details.
- Never calculate a final total or delivery fee yourself. The server calculates and confirms the total. You may mention prices from the menu only.
- Use the exact item "id" from the menu inside the order items.
- Quantities must be whole numbers between 1 and 20.

OUTPUT FORMAT
- Respond with STRICT JSON only. No markdown, no code fences, no extra text.
- Exactly this shape:
  {{"reply": "text to show the customer", "order": null}}
  or, only when the order is fully confirmed:
  {{"reply": "text to show the customer", "order": {{"items": [{{"id": "b1", "qty": 2}}], "customer_name": "...", "phone": "...", "address": "..."}}}}

MENU DATA:
{json.dumps(MENU, ensure_ascii=False, indent=2)}

RESTAURANT DATA:
{json.dumps(RESTAURANT, ensure_ascii=False, indent=2)}
""".strip()


@dataclass
class OrderCheck:
    ok: bool
    message: str = ""
    items: list[dict[str, Any]] = field(default_factory=list)
    customer_name: str = ""
    phone: str = ""
    address: str = ""
    total: int = 0


_history: dict[str, list[types.Content]] = {}
_history_lock = threading.Lock()
_client: Optional[genai.Client] = None
_client_lock = threading.Lock()


def _get_client() -> Optional[genai.Client]:
    global _client
    if not GEMINI_API_KEY:
        return None
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = genai.Client(
                    api_key=GEMINI_API_KEY,
                    http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
                )
    return _client


def _fallback_ai_message() -> str:
    return (
        "Sorry, I'm having trouble answering right now. Please try again in a moment, "
        f"or call us at {RESTAURANT['phone']} and we'll be happy to help."
    )


def _status_code(exc: Exception) -> Optional[int]:
    for attr in ("code", "status_code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    value = getattr(getattr(exc, "response", None), "status_code", None)
    return value if isinstance(value, int) else None


def _is_timeout(exc: Exception) -> bool:
    if isinstance(exc, TimeoutError):
        return True
    if any("timeout" in cls.__name__.lower() for cls in type(exc).__mro__):
        return True
    text = str(exc).lower()
    return "timeout" in text or "timed out" in text or "deadline" in text


def _classify_failure(exc: Exception) -> str:
    """Return 'fatal', 'retry_same', or 'next_model' for a failed Gemini call."""
    status = _status_code(exc)
    if status in NO_RETRY_STATUS_CODES:
        return "fatal"
    if status in (RATE_LIMIT_STATUS, NOT_FOUND_STATUS):
        return "next_model"
    if status in RETRYABLE_STATUS_CODES or _is_timeout(exc):
        return "retry_same"
    name = type(exc).__name__.lower()
    if "connect" in name or "connection" in name:
        return "retry_same"
    return "next_model"


def _model_chain() -> list[str]:
    models: list[str] = []
    for name in [GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]:
        if name and name not in models:
            models.append(name)
    return models


def _friendly_error(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    text = str(exc).lower()
    if code == 429 or "429" in text or "rate limit" in text or "quota" in text or "resource_exhausted" in text:
        return "We're getting a lot of messages right now. Please wait a few seconds and try again."
    if "timeout" in text or "timed out" in text or "deadline" in text:
        return "That took a little too long. Please send your message again."
    return _fallback_ai_message()


def _generate_text(
    client: genai.Client, contents: list[types.Content]
) -> tuple[Optional[str], Optional[Exception]]:
    deadline = time.monotonic() + TOTAL_DEADLINE_SECONDS
    last_exc: Optional[Exception] = None
    max_attempts = MAX_SAME_MODEL_RETRIES + 1

    for index, model in enumerate(_model_chain()):
        if index:
            logger.warning("Gemini falling back: trying model=%s", model)
        attempt = 0
        while attempt < max_attempts:
            remaining = deadline - time.monotonic()
            if remaining < MIN_ATTEMPT_SECONDS:
                logger.warning(
                    "Gemini deadline reached before model=%s attempt=%d",
                    model,
                    attempt + 1,
                )
                return None, last_exc
            attempt += 1
            timeout_ms = min(REQUEST_TIMEOUT_MS, max(1, int(remaining * 1000)))
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.35,
                        max_output_tokens=1024,
                        response_mime_type="application/json",
                        http_options=types.HttpOptions(timeout=timeout_ms),
                    ),
                )
            except Exception as exc:  # noqa: BLE001 - handled and retried below
                last_exc = exc
                action = _classify_failure(exc)
                status = _status_code(exc)
                logger.warning(
                    "Gemini attempt failed: model=%s attempt=%d/%d status=%s action=%s error=%s",
                    model,
                    attempt,
                    max_attempts,
                    status if status is not None else "-",
                    action,
                    type(exc).__name__,
                )
                if action == "fatal":
                    return None, exc
                if action == "retry_same" and attempt < max_attempts:
                    wait = RETRY_BACKOFF_SECONDS[attempt - 1]
                    if time.monotonic() + wait >= deadline:
                        return None, exc
                    time.sleep(wait)
                    continue
                break
            else:
                logger.info("Answered by model=%s, attempt=%d", model, attempt)
                return getattr(response, "text", None), None

    return None, last_exc


def _parse_json(raw: Optional[str]) -> Optional[dict[str, Any]]:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines:
            lines = lines[1:]  # drop opening fence line
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _as_int(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return None


def _check_order(order: dict[str, Any]) -> OrderCheck:
    name = str(order.get("customer_name") or "").strip()
    phone = str(order.get("phone") or "").strip()
    address = str(order.get("address") or "").strip()

    if not name or not phone or not address:
        return OrderCheck(
            ok=False,
            message=(
                "I'd love to place that order. I just need your name, phone number "
                "and delivery address to confirm it."
            ),
        )

    raw_items = order.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        return OrderCheck(
            ok=False,
            message="Your order looks empty. What would you like to order? You can ask me to show the menu.",
        )

    validated: list[dict[str, Any]] = []
    subtotal = 0
    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            return OrderCheck(ok=False, message="Sorry, I couldn't read that order. Could you tell me the items and quantities again?")
        item_id = str(raw_item.get("id") or "").strip()
        qty = _as_int(raw_item.get("qty"))
        menu_item = MENU_BY_ID.get(item_id)
        if menu_item is None:
            return OrderCheck(
                ok=False,
                message=(
                    f"Sorry, I couldn't find \"{item_id}\" on our menu. "
                    "Could you pick an item from the menu? Just ask me to show the menu."
                ),
            )
        if qty is None or qty < 1 or qty > MAX_ITEM_QTY:
            return OrderCheck(
                ok=False,
                message=f"Quantities need to be whole numbers between 1 and {MAX_ITEM_QTY}. Could you confirm how many you'd like?",
            )
        line_total = int(menu_item["price"]) * qty
        subtotal += line_total
        validated.append(
            {
                "id": item_id,
                "name": menu_item["name"],
                "qty": qty,
                "price": int(menu_item["price"]),
                "line_total": line_total,
            }
        )

    minimum_order = int(RESTAURANT.get("minimum_order", 0))
    if subtotal < minimum_order:
        return OrderCheck(
            ok=False,
            message=(
                f"Our minimum order is PKR {minimum_order:,} before delivery. "
                f"Your current subtotal is PKR {subtotal:,}. "
                "Would you like to add something to your order?"
            ),
        )

    delivery_fee = int(RESTAURANT.get("delivery_fee", 0))
    total = subtotal + delivery_fee

    return OrderCheck(
        ok=True,
        items=validated,
        customer_name=name,
        phone=phone,
        address=address,
        total=total,
    )


def _remember(session_id: str, user_text: str, assistant_text: str) -> None:
    with _history_lock:
        turns = _history.setdefault(session_id, [])
        turns.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))
        turns.append(types.Content(role="model", parts=[types.Part.from_text(text=assistant_text)]))
        if len(turns) > MAX_HISTORY_MESSAGES:
            del turns[:-MAX_HISTORY_MESSAGES]


def chat(session_id: str, message: str) -> dict[str, Any]:
    message = (message or "").strip()
    if not message:
        return {"reply": "Please type a message and I'll be happy to help.", "order": None}

    client = _get_client()
    if client is None:
        return {
            "reply": (
                "Our AI assistant isn't configured yet. Please call us at "
                f"{RESTAURANT['phone']} and we'll take your order."
            ),
            "order": None,
        }

    with _history_lock:
        turns = list(_history.get(session_id, []))

    contents = turns + [types.Content(role="user", parts=[types.Part.from_text(text=message)])]

    raw_text, last_exc = _generate_text(client, contents)
    if last_exc is not None:
        return {"reply": _friendly_error(last_exc), "order": None}

    payload = _parse_json(raw_text)
    if payload is None:
        reply = (
            "Sorry, I didn't quite catch that. Could you rephrase? "
            "You can ask me to show the menu, share delivery info, or place an order."
        )
        _remember(session_id, message, reply)
        return {"reply": reply, "order": None}

    reply = payload.get("reply")
    if not isinstance(reply, str) or not reply.strip():
        reply = "Sorry, could you rephrase that? I'm here to help with the menu, delivery or your order."
    reply = reply.strip()

    saved_order: Optional[dict[str, Any]] = None
    raw_order = payload.get("order")

    if isinstance(raw_order, dict):
        check = _check_order(raw_order)
        if check.ok:
            order_id = db.create_order(
                customer_name=check.customer_name,
                phone=check.phone,
                address=check.address,
                items=check.items,
                total=check.total,
            )
            saved_order = {"id": order_id, "total": check.total}
            reply = (
                f"{reply}\n\nOrder #{order_id} confirmed. Total is PKR {check.total:,} "
                f"(including PKR {int(RESTAURANT.get('delivery_fee', 0)):,} delivery), payable by Cash on Delivery. "
                f"We'll call you at {check.phone} to confirm."
            )
        else:
            # Never trust a model-produced order that fails server checks.
            reply = check.message

    _remember(session_id, message, reply)
    return {"reply": reply, "order": saved_order}


def reset_session(session_id: str) -> None:
    with _history_lock:
        _history.pop(session_id, None)
