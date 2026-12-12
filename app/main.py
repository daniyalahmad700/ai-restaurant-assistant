from __future__ import annotations

import hmac
from contextlib import asynccontextmanager
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, db
from .config import (
    ADMIN_COOKIE_NAME,
    ADMIN_COOKIE_VALUE,
    ADMIN_PASSWORD,
    SESSION_COOKIE_MAX_AGE,
    STATIC_DIR,
    admin_is_configured,
)

VALID_STATUSES = set(db.VALID_STATUSES)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="AI Restaurant Assistant", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class ChatRequest(BaseModel):
    session_id: str = ""
    message: str = ""


class StatusRequest(BaseModel):
    status: str = ""


def _is_admin(request: Request) -> bool:
    if not ADMIN_COOKIE_VALUE:
        return False
    token = request.cookies.get(ADMIN_COOKIE_NAME, "")
    return hmac.compare_digest(token, ADMIN_COOKIE_VALUE)


def _unauthorized() -> JSONResponse:
    return JSONResponse({"detail": "Unauthorized"}, status_code=401)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/admin")
async def admin_page(request: Request):
    if _is_admin(request):
        return FileResponse(STATIC_DIR / "admin.html")
    return FileResponse(STATIC_DIR / "login.html")


@app.get("/api/admin/status")
async def admin_status(request: Request):
    return {
        "configured": admin_is_configured(),
        "authenticated": _is_admin(request),
    }


@app.post("/admin/login")
async def admin_login(request: Request):
    if not admin_is_configured():
        return FileResponse(STATIC_DIR / "login.html", status_code=503)
    raw_body = (await request.body()).decode("utf-8", errors="ignore")
    submitted = parse_qs(raw_body).get("password", [""])[0]
    if submitted and hmac.compare_digest(submitted, ADMIN_PASSWORD):
        response = RedirectResponse("/admin", status_code=303)
        response.set_cookie(
            ADMIN_COOKIE_NAME,
            ADMIN_COOKIE_VALUE,
            max_age=SESSION_COOKIE_MAX_AGE,
            httponly=True,
            samesite="lax",
        )
        return response
    return RedirectResponse("/admin?error=1", status_code=303)


@app.post("/admin/logout")
async def admin_logout():
    response = RedirectResponse("/admin", status_code=303)
    response.delete_cookie(ADMIN_COOKIE_NAME)
    return response


@app.get("/api/admin/orders")
async def admin_orders(request: Request):
    if not _is_admin(request):
        return _unauthorized()
    return {"orders": db.list_orders()}


@app.post("/api/admin/orders/{order_id}/status")
async def admin_update_status(order_id: int, request: Request, payload: StatusRequest):
    if not _is_admin(request):
        return _unauthorized()
    if payload.status not in VALID_STATUSES:
        return JSONResponse({"detail": "Invalid status"}, status_code=400)
    updated = db.update_order_status(order_id, payload.status)
    if not updated:
        return JSONResponse({"detail": "Order not found"}, status_code=404)
    return {"ok": True}


@app.post("/api/chat")
async def chat(payload: ChatRequest):
    session_id = (payload.session_id or "").strip()[:128]
    message = (payload.message or "").strip()[:2000]
    if not session_id:
        session_id = "anonymous"
    if not message:
        return {"reply": "Please type a message and I'll be happy to help.", "order": None}
    try:
        return ai.chat(session_id, message)
    except Exception:  # noqa: BLE001 - guarantee a friendly response, never a stack trace
        return {
            "reply": "Sorry, something went wrong on our side. Please try again in a moment.",
            "order": None,
        }


@app.get("/api/restaurant")
async def restaurant_info():
    return ai.RESTAURANT


@app.get("/health")
async def health():
    return {"status": "ok"}
