<div align="center">

# 🍔 AI Restaurant Assistant

**A chatbot that answers menu questions, takes orders in chat, and gives the owner a live orders dashboard.**

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-backend-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-AI-orange)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57?logo=sqlite&logoColor=white)

</div>

---

## 📌 The Problem

Restaurants and cafes answer the same questions all day: *"What is on the menu?", "What is the delivery fee?", "Are you open now?"*. Taking orders over phone or chat is slow, and mistakes in totals or addresses are common.

## ✅ The Solution

AI Restaurant Assistant is a web chatbot that:

- Answers customer questions using only the restaurant's own menu and info
- Takes orders by chatting and collects name, phone and address
- Calculates the total on the server, so prices can never be wrong
- Shows every order to the owner on a simple admin dashboard

The demo uses a sample restaurant called **Karachi Bites**. To use it for another restaurant, only the data files need to change.

---

## ✨ Features

| For customers | For the owner |
|---|---|
| Chat in English, Urdu or Roman Urdu | Password-protected dashboard |
| Menu, prices, timings and delivery info | All orders in one live table |
| Order directly in chat | Change status: New, Preparing, Delivered, Cancelled |
| Order number and total after confirmation | Auto-refresh every 15 seconds |
| Quick-reply buttons and typing indicator | Order counts and revenue at a glance |

### 🛡️ Reliability and safety

- **Server-side validation:** every item and quantity is checked against the menu, and the total is calculated by the server, never by the AI
- **No made-up answers:** if something is not in the menu data, the bot says so
- **Retry and fallback models:** if the AI service is busy or slow, the app retries and then switches to backup models
- **Friendly errors:** customers never see stack traces
- **Secrets stay out of code:** the API key and admin password live in a `.env` file that is never committed

---

## 🧰 Tech Stack

| Part | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| AI | Google Gemini (`google-genai` SDK), free tier |
| Database | SQLite |
| Frontend | HTML, CSS, vanilla JavaScript |
| Package manager | uv |

Everything used in this project is free.

---

## 🚀 Getting Started

### 1. Requirements

- Python 3.11 or newer
- [uv](https://docs.astral.sh/uv/)
- A free Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey)

### 2. Install

```bash
git clone https://github.com/daniyalahmad700/ai-restaurant-assistant.git
cd ai-restaurant-assistant
uv sync
```

### 3. Configure

Copy `.env.example` to `.env` and fill in your values:

```env
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
ADMIN_PASSWORD=choose-a-strong-password
```

Optional backup models, tried in order if the main model fails:

```env
GEMINI_FALLBACK_MODELS=gemini-3.5-flash-lite,gemini-2.5-flash
```

> Model names change over time. Check Google AI Studio for the free-tier models available to your account.

### 4. Run

```bash
uv run uvicorn app.main:app --reload
```

On Windows you can also double-click `start-app.bat`.

Then open:

- Customer chat: http://127.0.0.1:8000/
- Owner dashboard: http://127.0.0.1:8000/admin

---

## 🔁 Use it for another restaurant

Edit these two files, nothing else is required:

- `data/menu.json` — items, categories, prices
- `data/restaurant.json` — name, opening hours, delivery area, delivery fee, minimum order, payment methods

---

## 📁 Project Structure

```
ai-restaurant-assistant/
├── app/
│   ├── main.py        # API routes and admin
│   ├── ai.py          # Gemini calls, retry and fallback logic
│   ├── db.py          # SQLite orders
│   └── config.py      # Settings
├── data/
│   ├── menu.json
│   └── restaurant.json
├── static/            # Chat page, admin dashboard, CSS, JS
├── .env.example
└── pyproject.toml
```

---

## 🗺️ Roadmap

- [ ] WhatsApp integration
- [ ] Online payments
- [ ] Persistent cloud database
- [ ] Order notifications for the owner
- [ ] Multi-restaurant support

---

## 👤 Author

**Daniyal Ahmad**
GitHub: [@daniyalahmad700](https://github.com/daniyalahmad700)

---

<div align="center">

*Built as part of a weekly series of real-world AI projects.*

</div>