# Smart AI Chatbot Assistant

A full-stack, ChatGPT-style AI chatbot web application built with **Flask**,
**SQLite**, and vanilla **JavaScript**. Supports user accounts, persistent
chat history, real-time-feeling AI responses (OpenAI or Gemini), file-based
context, markdown + code rendering, PDF export, and a polished dark/light
glassmorphism UI.

---

## 1. Features

**Authentication**
- Registration with hashed passwords (Werkzeug's `generate_password_hash`)
- Login / logout with Flask-Login session management
- Duplicate username/email protection, minimum password length

**Chat**
- Create, rename, delete, and search conversations
- Full message history stored in SQLite
- Auto-scroll, typing indicator animation, per-message timestamps
- Distinct styling for user vs. bot bubbles

**AI**
- Works with **OpenAI** (`gpt-4o-mini`) or **Google Gemini** (`gemini-1.5-flash`)
- Automatically falls back to whichever provider has a key configured
- Sends the last N messages of a conversation as context memory
- Graceful error handling — API failures show a friendly in-chat message
  instead of crashing the app
- Message length limit (4000 characters, configurable)

**Extras**
- Upload a `.txt` / `.md` / `.csv` / `.log` file and ask questions about it
- Export any conversation to a PDF
- Markdown rendering + syntax-highlighted code blocks
- Copy-to-clipboard button on every message
- Thumbs up / down rating on AI responses
- Dark mode / light mode toggle (persisted in `localStorage`)
- Fully responsive layout (collapsible sidebar on mobile)

---

## 2. Project Structure

```
project/
│
├── app.py                # Main Flask app: routes, auth, chat API
├── config.py              # Configuration loaded from environment variables
├── models.py               # SQLAlchemy models: User, Chat, Message
├── ai_service.py            # OpenAI / Gemini API integration
├── utils.py                  # File upload validation + PDF export helpers
├── requirements.txt
├── .env.example              # Copy to .env and fill in your keys
├── database.db                # Created automatically on first run
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   └── dashboard.html
│
├── static/
│   ├── css/style.css
│   ├── js/chat.js
│   ├── images/
│   ├── uploads/            # Uploaded files land here
│   └── exports/            # Generated PDF exports land here
│
└── README.md
```

---

## 3. Database Schema

**users**
| column         | type      |
|----------------|-----------|
| id             | integer, PK |
| username       | string, unique |
| email          | string, unique |
| password_hash  | string |
| created_at     | datetime |

**chats**
| column     | type |
|------------|------|
| id         | integer, PK |
| user_id    | integer, FK → users.id |
| title      | string |
| created_at | datetime |

**messages**
| column    | type |
|-----------|------|
| id        | integer, PK |
| chat_id   | integer, FK → chats.id |
| sender    | string ('user' or 'bot') |
| message   | text |
| timestamp | datetime |
| rating    | string ('up' / 'down' / null) |

---

## 4. Installation & Setup

### Prerequisites
- Python 3.9+
- An OpenAI API key **or** a Google Gemini API key

### Steps

```bash
# 1. Clone / unzip the project, then move into it
cd project

# 2. (Recommended) create a virtual environment
python -m venv venv
source venv/bin/activate        # on Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# then open .env and fill in SECRET_KEY and OPENAI_API_KEY (or GEMINI_API_KEY)

# 5. Run the app
python app.py
```

The app will:
- Automatically create `database.db` and all tables on first run
- Start a development server at **http://localhost:5000**

Open that URL, register an account, and start chatting.

### Example `.env`

```env
SECRET_KEY=change-this-to-a-long-random-secret-string
DATABASE_URL=sqlite:///database.db
AI_PROVIDER=openai
OPENAI_API_KEY=sk-your-openai-key-here
GEMINI_API_KEY=your-gemini-key-here
FLASK_DEBUG=True
```

> If you don't have an OpenAI key, set `AI_PROVIDER=gemini` and fill in
> `GEMINI_API_KEY` instead — the app will use Gemini automatically.
> Get a free Gemini key at https://aistudio.google.com/app/apikey

---

## 5. How Each Feature Works

| Feature | Where implemented |
|---|---|
| Password hashing | `models.py` → `User.set_password` / `check_password` |
| Session management | `Flask-Login` in `app.py` |
| Send message → AI reply | `POST /api/chats/<id>/messages` in `app.py` |
| Context memory | Last `MAX_CONTEXT_MESSAGES` messages sent to the AI (`config.py`) |
| File upload context | `POST /api/upload` + `utils.extract_text_from_file` |
| PDF export | `GET /api/chats/<id>/export` + `utils.export_chat_to_pdf` (fpdf2) |
| Search chats | `GET /api/chats?q=...` (title + message content search) |
| Rename / delete chat | `PUT /api/chats/<id>/rename`, `DELETE /api/chats/<id>` |
| Ratings | `PUT /api/messages/<id>/rate` |
| Markdown + code highlighting | `marked.js` + `highlight.js` in `chat.js` |
| Dark/light theme | CSS variables in `style.css`, toggled via `chat.js` + `localStorage` |

---

## 6. Notes on Production Use

This project is configured for local development (`app.run(debug=True)`).
Before deploying publicly:
- Set `FLASK_DEBUG=False` and use a production WSGI server (e.g. Gunicorn)
- Use a strong, random `SECRET_KEY`
- Move to a production-grade database if you expect concurrent write load
  (SQLite is fine for small/personal deployments)
- Add HTTPS via a reverse proxy (e.g. Nginx)
- Consider rate-limiting the `/api/chats/<id>/messages` endpoint

---

## 7. Sample Screens (description)

- **Login / Register** — centered glass card on a soft gradient background,
  brand mark, inline validation error banners.
- **Dashboard** — left sidebar (new chat button, search box, chat list with
  hover-reveal rename/export/delete icons, user chip + logout), top navbar
  (chat title, attach-file icon, theme toggle), scrollable message area with
  rounded user/bot bubbles, and a floating composer with a send button and
  live character counter.
- **Dark mode** — deep navy background (`#0f1117`) with a violet accent.
- **Light mode** — soft off-white background (`#f5f6fa`) with the same
  violet accent for visual continuity.
