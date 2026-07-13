"""
models.py
---------
SQLAlchemy ORM models for the chatbot application.

Tables:
    User    - registered users, with hashed passwords
    Chat    - a conversation belonging to a user
    Message - a single message inside a chat (from either 'user' or 'bot')
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model, UserMixin):
    """A registered application user."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # One user has many chats; deleting a user deletes their chats too
    chats = db.relationship(
        "Chat", backref="user", lazy=True, cascade="all, delete-orphan",
        order_by="Chat.created_at.desc()"
    )

    def set_password(self, password):
        """Hash and store the given plaintext password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Chat(db.Model):
    """A single conversation thread belonging to a user."""

    __tablename__ = "chats"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(200), default="New Chat")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # One chat has many messages; deleting a chat deletes its messages too
    messages = db.relationship(
        "Message", backref="chat", lazy=True, cascade="all, delete-orphan",
        order_by="Message.timestamp"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }

    def __repr__(self):
        return f"<Chat {self.id} - {self.title}>"


class Message(db.Model):
    """A single message within a chat, sent either by the user or the bot."""

    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.Integer, db.ForeignKey("chats.id"), nullable=False, index=True)
    sender = db.Column(db.String(10), nullable=False)  # 'user' or 'bot'
    message = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    rating = db.Column(db.String(10), nullable=True)  # 'up', 'down', or NULL

    def to_dict(self):
        return {
            "id": self.id,
            "sender": self.sender,
            "message": self.message,
            "timestamp": self.timestamp.strftime("%Y-%m-%d %H:%M"),
            "rating": self.rating,
        }

    def __repr__(self):
        return f"<Message {self.id} ({self.sender})>"
