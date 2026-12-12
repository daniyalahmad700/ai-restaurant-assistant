(function () {
  "use strict";

  const messagesEl = document.getElementById("messages");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("messageInput");
  const sendBtn = document.getElementById("sendBtn");
  const quickReplies = document.getElementById("quickReplies");
  const resetBtn = document.getElementById("resetBtn");

  const STORAGE_KEY = "kb_chat_session";
  const WELCOME =
    "Hi, I'm Rumi from Karachi Bites. I can show you the menu, share delivery and timing details, or take your order right here. What can I get you?";

  let busy = false;

  function newSessionId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "s-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  }

  function getSessionId() {
    let id = null;
    try {
      id = localStorage.getItem(STORAGE_KEY);
    } catch (err) {
      id = null;
    }
    if (!id) {
      id = newSessionId();
      try {
        localStorage.setItem(STORAGE_KEY, id);
      } catch (err) {
        /* storage may be unavailable in private mode; in-memory is fine */
      }
    }
    return id;
  }

  function scrollToBottom() {
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addMessage(text, who, order) {
    const row = document.createElement("div");
    row.className = "msg " + who;

    const avatar = document.createElement("div");
    avatar.className = "mini-avatar";
    avatar.textContent = who === "user" ? "You" : "R";
    avatar.setAttribute("aria-hidden", "true");

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text;

    if (order) {
      const tag = document.createElement("div");
      tag.className = "order-tag";
      tag.textContent = "Order #" + order.id + " · PKR " + Number(order.total).toLocaleString();
      bubble.appendChild(tag);
    }

    row.appendChild(avatar);
    row.appendChild(bubble);
    messagesEl.appendChild(row);
    scrollToBottom();
    return row;
  }

  function showTyping() {
    const row = document.createElement("div");
    row.className = "msg bot typing";
    row.id = "typingRow";

    const avatar = document.createElement("div");
    avatar.className = "mini-avatar";
    avatar.textContent = "R";
    avatar.setAttribute("aria-hidden", "true");

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    for (let i = 0; i < 3; i += 1) {
      const dot = document.createElement("span");
      dot.className = "dot";
      bubble.appendChild(dot);
    }

    row.appendChild(avatar);
    row.appendChild(bubble);
    messagesEl.appendChild(row);
    scrollToBottom();
  }

  function hideTyping() {
    const row = document.getElementById("typingRow");
    if (row) {
      row.remove();
    }
  }

  function setBusy(value) {
    busy = value;
    sendBtn.disabled = value;
    quickReplies.querySelectorAll("button").forEach(function (btn) {
      btn.disabled = value;
    });
  }

  async function sendMessage(text) {
    const message = (text || "").trim();
    if (!message || busy) {
      return;
    }

    addMessage(message, "user");
    input.value = "";
    autoGrow();
    setBusy(true);
    showTyping();

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: getSessionId(), message: message }),
      });

      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }

      const data = await response.json();
      hideTyping();

      const replyText =
        data && typeof data.reply === "string" && data.reply.trim()
          ? data.reply
          : "Sorry, I didn't get a response. Please try again.";
      addMessage(replyText, "bot", data && data.order ? data.order : null);
    } catch (err) {
      hideTyping();
      addMessage(
        "I couldn't reach the restaurant right now. Please check your connection and try again in a moment.",
        "bot"
      );
    } finally {
      setBusy(false);
      input.focus();
    }
  }

  function autoGrow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 120) + "px";
  }

  function startFreshChat() {
    hideTyping();
    messagesEl.innerHTML = "";
    addMessage(WELCOME, "bot");
    setBusy(false);
    input.value = "";
    autoGrow();
    input.focus();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    sendMessage(input.value);
  });

  input.addEventListener("input", autoGrow);

  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(input.value);
    }
  });

  quickReplies.addEventListener("click", function (event) {
    const button = event.target.closest("button[data-text]");
    if (button) {
      sendMessage(button.getAttribute("data-text"));
    }
  });

  resetBtn.addEventListener("click", function () {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (err) {
      /* ignore */
    }
    startFreshChat();
  });

  async function loadRestaurantFacts() {
    try {
      const response = await fetch("/api/restaurant");
      if (!response.ok) {
        return;
      }
      const info = await response.json();
      const hours = document.getElementById("factHours");
      const fee = document.getElementById("factFee");
      const pay = document.getElementById("factPay");
      const area = document.getElementById("factArea");
      const pill = document.getElementById("heroPill");

      if (hours && info.opening_hours) hours.textContent = info.opening_hours;
      if (fee && info.delivery_fee != null) {
        fee.textContent =
          "PKR " + Number(info.delivery_fee).toLocaleString() +
          " · Minimum PKR " + Number(info.minimum_order || 0).toLocaleString();
      }
      if (pay && Array.isArray(info.payment_methods) && info.payment_methods.length) {
        pay.textContent = info.payment_methods.join(", ");
      }
      if (area && info.delivery_area) area.textContent = info.delivery_area;
      if (pill && info.opening_hours) pill.textContent = "Open daily · " + info.opening_hours;
    } catch (err) {
      /* keep the static fallback values */
    }
  }

  startFreshChat();
  loadRestaurantFacts();
})();
