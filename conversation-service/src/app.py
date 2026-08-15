"""Conversation orchestration: stores messages and asks the model service."""
import os
import uuid
import requests
from flask import Flask, jsonify, request


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(STORAGE_URL=os.getenv("STORAGE_URL", "http://storage-service:8080"), MODEL_URL=os.getenv("MODEL_URL", "http://model-service:8080"), REQUEST_TIMEOUT=int(os.getenv("REQUEST_TIMEOUT", "120")))

    @app.get("/healthz")
    def healthz(): return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        """Do not route chats here until both downstream services are ready."""
        try:
            storage = requests.get(f"{app.config['STORAGE_URL']}/readyz", timeout=5)
            model = requests.get(f"{app.config['MODEL_URL']}/readyz", timeout=5)
            storage.raise_for_status()
            model.raise_for_status()
        except requests.RequestException as error:
            return jsonify(status="not ready", error=str(error)), 503
        return jsonify(status="ready")

    @app.post("/v1/conversations/<conversation_id>/chat")
    def chat(conversation_id):
        user_id, body = request.headers.get("X-User-ID"), request.get_json(silent=True) or {}
        prompt = body.get("prompt")
        if not user_id or not isinstance(prompt, str) or not prompt.strip(): return jsonify(error="authenticated user and prompt are required"), 400
        headers = {"X-User-ID": user_id}
        try:
            saved = requests.post(f"{app.config['STORAGE_URL']}/v1/conversations/{conversation_id}/messages", headers=headers, json={"role": "user", "content": prompt}, timeout=10)
            saved.raise_for_status()
            model = requests.post(f"{app.config['MODEL_URL']}/v1/generate", json={"prompt": prompt}, timeout=app.config["REQUEST_TIMEOUT"])
            model.raise_for_status()
            answer = model.json()["response"]
            requests.post(f"{app.config['STORAGE_URL']}/v1/conversations/{conversation_id}/messages", headers=headers, json={"role": "assistant", "content": answer}, timeout=10).raise_for_status()
        except (requests.RequestException, KeyError, ValueError) as error:
            return jsonify(error="conversation dependency failed", detail=str(error)), 502
        return jsonify(conversation_id=conversation_id, response=answer)

    @app.post("/v1/conversations")
    def create_conversation(): return jsonify(id=str(uuid.uuid4())), 201

    @app.get("/v1/conversations/<conversation_id>/messages")
    def history(conversation_id):
        response = requests.get(f"{app.config['STORAGE_URL']}/v1/conversations/{conversation_id}/messages", headers={"X-User-ID": request.headers.get("X-User-ID", "")}, timeout=10)
        return (response.content, response.status_code, {"Content-Type": "application/json"})

    return app


app = create_app()
