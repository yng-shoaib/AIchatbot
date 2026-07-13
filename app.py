"""
app.py
------
Main Flask application entry point.

Sets up:
    - Flask app + config
    - SQLAlchemy database
    - Flask-Login for session-based authentication
    - Auth routes (register / login / logout)
    - Chat routes (dashboard page + JSON API used by static/js/chat.js)

Run with:
    python app.py
"""

import os
from datetime import datetime

from flask import (
    Flask, render_template, redirect, url_for, request,
    jsonify, flash, send_from_directory, abort
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required,
    current_user
)
from werkzeug.utils import secure_filename

from config import Config
from models import db, User, Chat, Message
from ai_service import AIService
from utils import allowed_file, extract_text_from_file, export_chat_to_pdf

# ---------------------------------------------------------------------
# App & extension setup
# ---------------------------------------------------------------------

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access the chatbot."
login_manager.login_message_category = "warning"

ai_service = AIService()

os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(Config.EXPORT_FOLDER, exist_ok=True)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------

@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # --- Validation ---
        if not username or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if User.query.filter_by(username=username).first():
            flash("That username is already taken.", "danger")
            return render_template("register.html")

        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
            return render_template("register.html")

        # --- Create user ---
        try:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
        except Exception:
            db.session.rollback()
            flash("Something went wrong while creating your account. Please try again.", "danger")
            return render_template("register.html")

        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username_or_email = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter(
            (User.username == username_or_email) | (User.email == username_or_email.lower())
        ).first()

        if user and user.check_password(password):
            login_user(user, remember=remember)
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dashboard"))

        flash("Invalid username/email or password.", "danger")
        return render_template("login.html")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------
# Main dashboard page
# ---------------------------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():
    chats = Chat.query.filter_by(user_id=current_user.id).order_by(Chat.created_at.desc()).all()
    return render_template("dashboard.html", chats=chats)


# ---------------------------------------------------------------------
# Chat JSON API
# ---------------------------------------------------------------------

def _get_owned_chat_or_404(chat_id):
    """Fetch a chat, ensuring it belongs to the current user."""
    chat = db.session.get(Chat, chat_id)
    if chat is None or chat.user_id != current_user.id:
        abort(404)
    return chat


@app.route("/api/chats", methods=["GET"])
@login_required
def api_list_chats():
    """List all chats for the current user, optionally filtered by a search query."""
    query = request.args.get("q", "").strip()

    chats_query = Chat.query.filter_by(user_id=current_user.id)

    if query:
        # Search by chat title OR by content of any message inside it
        matching_chat_ids = {
            m.chat_id for m in Message.query.join(Chat)
            .filter(Chat.user_id == current_user.id)
            .filter(Message.message.ilike(f"%{query}%"))
            .all()
        }
        chats_query = chats_query.filter(
            db.or_(Chat.title.ilike(f"%{query}%"), Chat.id.in_(matching_chat_ids or [-1]))
        )

    chats = chats_query.order_by(Chat.created_at.desc()).all()
    return jsonify([c.to_dict() for c in chats])


@app.route("/api/chats", methods=["POST"])
@login_required
def api_create_chat():
    """Start a new, empty conversation."""
    chat = Chat(user_id=current_user.id, title="New Chat")
    db.session.add(chat)
    db.session.commit()
    return jsonify(chat.to_dict()), 201


@app.route("/api/chats/<int:chat_id>", methods=["GET"])
@login_required
def api_get_chat(chat_id):
    """Fetch a chat's full message history."""
    chat = _get_owned_chat_or_404(chat_id)
    return jsonify({
        "chat": chat.to_dict(),
        "messages": [m.to_dict() for m in chat.messages],
    })


@app.route("/api/chats/<int:chat_id>", methods=["DELETE"])
@login_required
def api_delete_chat(chat_id):
    chat = _get_owned_chat_or_404(chat_id)
    db.session.delete(chat)
    db.session.commit()
    return jsonify({"success": True})


@app.route("/api/chats/<int:chat_id>/rename", methods=["PUT"])
@login_required
def api_rename_chat(chat_id):
    chat = _get_owned_chat_or_404(chat_id)
    data = request.get_json(silent=True) or {}
    new_title = (data.get("title") or "").strip()

    if not new_title:
        return jsonify({"error": "Title cannot be empty."}), 400
    if len(new_title) > 200:
        new_title = new_title[:200]

    chat.title = new_title
    db.session.commit()
    return jsonify(chat.to_dict())


@app.route("/api/chats/<int:chat_id>/messages", methods=["POST"])
@login_required
def api_send_message(chat_id):
    """
    Send a user message to a chat, get an AI response, and store both.
    This is the core endpoint the chat UI calls for every turn.
    """
    chat = _get_owned_chat_or_404(chat_id)
    data = request.get_json(silent=True) or {}
    user_text = (data.get("message") or "").strip()
    file_context = data.get("file_context")  # optional text extracted from an uploaded file

    if not user_text:
        return jsonify({"error": "Message cannot be empty."}), 400

    if len(user_text) > Config.MAX_MESSAGE_LENGTH:
        return jsonify({
            "error": f"Message is too long (max {Config.MAX_MESSAGE_LENGTH} characters)."
        }), 400

    # Save the user's message first
    user_msg = Message(chat_id=chat.id, sender="user", message=user_text)
    db.session.add(user_msg)

    # Auto-title new chats based on the first message
    if chat.title == "New Chat":
        chat.title = (user_text[:40] + "...") if len(user_text) > 40 else user_text

    db.session.commit()

    # Build conversation context (most recent N messages) for the AI call
    history = (
        Message.query.filter_by(chat_id=chat.id)
        .order_by(Message.timestamp.desc())
        .limit(Config.MAX_CONTEXT_MESSAGES)
        .all()
    )
    history.reverse()  # oldest first

    context_messages = [
        {"role": "user" if m.sender == "user" else "assistant", "content": m.message}
        for m in history
    ]

    success, ai_text = ai_service.generate_response(context_messages, file_context=file_context)

    if not success:
        # Store the failure as a bot message too, so it's visible in history,
        # but flag it so the frontend can style it as an error.
        error_msg = Message(chat_id=chat.id, sender="bot", message=ai_text)
        db.session.add(error_msg)
        db.session.commit()
        return jsonify({
            "user_message": user_msg.to_dict(),
            "bot_message": error_msg.to_dict(),
            "chat": chat.to_dict(),
            "ai_error": True,
        }), 200

    bot_msg = Message(chat_id=chat.id, sender="bot", message=ai_text)
    db.session.add(bot_msg)
    db.session.commit()

    return jsonify({
        "user_message": user_msg.to_dict(),
        "bot_message": bot_msg.to_dict(),
        "chat": chat.to_dict(),
        "ai_error": False,
    })


@app.route("/api/messages/<int:message_id>/rate", methods=["PUT"])
@login_required
def api_rate_message(message_id):
    """Thumbs up / down on a bot message."""
    msg = db.session.get(Message, message_id)
    if msg is None:
        abort(404)

    chat = db.session.get(Chat, msg.chat_id)
    if chat is None or chat.user_id != current_user.id:
        abort(404)

    data = request.get_json(silent=True) or {}
    rating = data.get("rating")
    if rating not in ("up", "down", None):
        return jsonify({"error": "Rating must be 'up', 'down', or null."}), 400

    # Toggle off if the same rating is clicked again (handled client-side too)
    msg.rating = rating
    db.session.commit()
    return jsonify(msg.to_dict())


@app.route("/api/upload", methods=["POST"])
@login_required
def api_upload_file():
    """
    Accept a text file upload and return its extracted content so the
    frontend can attach it as context for the next chat message.
    """
    if "file" not in request.files:
        return jsonify({"error": "No file part in the request."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "error": f"Unsupported file type. Allowed: {', '.join(Config.ALLOWED_EXTENSIONS)}"
        }), 400

    filename = secure_filename(file.filename)
    safe_name = f"{current_user.id}_{int(datetime.utcnow().timestamp())}_{filename}"
    filepath = os.path.join(Config.UPLOAD_FOLDER, safe_name)

    try:
        file.save(filepath)
        content = extract_text_from_file(filepath)
    except Exception as exc:
        return jsonify({"error": f"Could not read file: {exc}"}), 500

    return jsonify({
        "filename": filename,
        "content": content[:20000],  # cap to keep payloads reasonable
    })


@app.route("/api/chats/<int:chat_id>/export", methods=["GET"])
@login_required
def api_export_chat(chat_id):
    """Export a chat's full history as a downloadable PDF."""
    chat = _get_owned_chat_or_404(chat_id)
    messages = Message.query.filter_by(chat_id=chat.id).order_by(Message.timestamp).all()

    if not messages:
        return jsonify({"error": "This chat has no messages to export."}), 400

    safe_title = "".join(c for c in (chat.title or "chat") if c.isalnum() or c in (" ", "_", "-")).strip()
    filename = f"{safe_title or 'chat'}_{chat.id}.pdf"
    output_path = os.path.join(Config.EXPORT_FOLDER, filename)

    try:
        export_chat_to_pdf(chat, messages, output_path)
    except Exception as exc:
        return jsonify({"error": f"Failed to generate PDF: {exc}"}), 500

    return send_from_directory(Config.EXPORT_FOLDER, filename, as_attachment=True)


# ---------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found."}), 404
    return render_template("login.html"), 404


@app.errorhandler(500)
def server_error(e):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error."}), 500
    return render_template("login.html"), 500


# ---------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------

def create_tables():
    with app.app_context():
        db.create_all()


if __name__ == "__main__":
    create_tables()
    app.run(debug=Config.DEBUG, host="0.0.0.0", port=5000)
