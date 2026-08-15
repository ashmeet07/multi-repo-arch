"""Persistent conversation store. Only the conversation service calls this API."""
import os
import sqlite3
import uuid
from flask import Flask, jsonify, request


def create_app():
    app = Flask(__name__)
    app.config["DATABASE"] = os.getenv("DATABASE_PATH", "/data/conversations.db")

    def db():
        os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
        connection = sqlite3.connect(app.config["DATABASE"])
        connection.row_factory = sqlite3.Row
        connection.execute("CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, conversation_id TEXT, user_id TEXT, role TEXT, content TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
        return connection

    @app.get("/healthz")
    def healthz(): return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        """Verify that the mounted SQLite volume can be initialized."""
        try:
            connection = db()
            connection.close()
        except sqlite3.Error as error:
            return jsonify(status="not ready", error=str(error)), 503
        return jsonify(status="ready")

    @app.get("/v1/conversations/<conversation_id>/messages")
    def messages(conversation_id):
        connection = db()
        rows = connection.execute("SELECT role, content, created_at FROM messages WHERE conversation_id = ? AND user_id = ? ORDER BY created_at", (conversation_id, request.headers.get("X-User-ID"))).fetchall()
        connection.close()
        return jsonify(messages=[dict(row) for row in rows])

    @app.post("/v1/conversations/<conversation_id>/messages")
    def add_message(conversation_id):
        body = request.get_json(silent=True) or {}
        if body.get("role") not in {"user", "assistant"} or not isinstance(body.get("content"), str):
            return jsonify(error="role and content are required"), 400
        connection = db()
        connection.execute("INSERT INTO messages (id, conversation_id, user_id, role, content) VALUES (?, ?, ?, ?, ?)", (str(uuid.uuid4()), conversation_id, request.headers.get("X-User-ID"), body["role"], body["content"]))
        connection.commit(); connection.close()
        return jsonify(status="created"), 201

    return app


app = create_app()
