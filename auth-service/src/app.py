"""Authentication service for the local Ollama platform."""
import base64
import hashlib
import hmac
import json
import os
import sqlite3
import time
import uuid

from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash


def _token(payload, secret):
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=os.getenv("DATABASE_PATH", "/data/auth.db"),
        TOKEN_SECRET=os.getenv("TOKEN_SECRET", "change-me-for-production"),
        TOKEN_TTL_SECONDS=int(os.getenv("TOKEN_TTL_SECONDS", "3600")),
    )

    def db():
        os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
        connection = sqlite3.connect(app.config["DATABASE"])
        connection.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE, password_hash TEXT)")
        return connection

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        """Only accept traffic after the persistent user store is usable."""
        try:
            connection = db()
            connection.close()
        except sqlite3.Error as error:
            return jsonify(status="not ready", error=str(error)), 503
        return jsonify(status="ready")

    @app.post("/v1/auth/register")
    def register():
        body = request.get_json(silent=True) or {}
        email, password = body.get("email", "").strip().lower(), body.get("password", "")
        if not email or len(password) < 8:
            return jsonify(error="email and a password of at least 8 characters are required"), 400
        try:
            connection = db()
            user_id = str(uuid.uuid4())
            # Explicit PBKDF2 keeps hashes portable across local Python builds and
            # the Python 3.12 container image.
            connection.execute("INSERT INTO users VALUES (?, ?, ?)", (user_id, email, generate_password_hash(password, method="pbkdf2:sha256")))
            connection.commit()
        except sqlite3.IntegrityError:
            return jsonify(error="email is already registered"), 409
        finally:
            if 'connection' in locals(): connection.close()
        return jsonify(id=user_id, email=email), 201

    @app.post("/v1/auth/login")
    def login():
        body = request.get_json(silent=True) or {}
        connection = db()
        row = connection.execute("SELECT id, password_hash FROM users WHERE email = ?", (body.get("email", "").strip().lower(),)).fetchone()
        connection.close()
        if not row or not check_password_hash(row[1], body.get("password", "")):
            return jsonify(error="invalid credentials"), 401
        expires_at = int(time.time()) + app.config["TOKEN_TTL_SECONDS"]
        return jsonify(access_token=_token({"sub": row[0], "exp": expires_at}, app.config["TOKEN_SECRET"]), expires_at=expires_at)

    @app.post("/v1/auth/verify")
    def verify():
        token = (request.get_json(silent=True) or {}).get("token", "")
        try:
            body, signature = token.split(".", 1)
            expected = hmac.new(app.config["TOKEN_SECRET"].encode(), body.encode(), hashlib.sha256).hexdigest()
            payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
            if not hmac.compare_digest(signature, expected) or payload["exp"] < time.time(): raise ValueError
        except (ValueError, KeyError, json.JSONDecodeError):
            return jsonify(error="invalid or expired token"), 401
        return jsonify(user_id=payload["sub"])

    return app


app = create_app()
