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

Restaurants and cafes answer the same questions all day: *"What is on the menu?", "What is the delivery fee?", "Are you open now?"*. Taking orders over phone or chat is slow and mistakes in totals or addresses are common.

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

- **Server-side validation:** every item and quantity is checked against the menu and the total is calculated by the server, never by the AI
- **No made-up answers:** if something is not in the menu data, the bot says so
- **Retry and fallback models:** if the AI service is busy or slow, the app retries and then switches to backup models
- **Friendly errors:** customers never see stack traces
- **Secrets stay out of code:** API key and admin password live in a `.env` file that is never committed

---

## 🖼️ Screenshots

| Customer chat | Admin dashboard |
|---|---|
| ![Chat](docs/screenshots/chat.png) | ![Admin](docs/screenshots/admin.png) |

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
