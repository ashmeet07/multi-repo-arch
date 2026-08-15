"""Public API gateway: authentication and routing for the chat platform."""
import os
import requests
from flask import Flask, jsonify, request, Response


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(AUTH_URL=os.getenv("AUTH_URL", "http://auth-service:8080"), CONVERSATION_URL=os.getenv("CONVERSATION_URL", "http://conversation-service:8080"), FRONTEND_ORIGIN=os.getenv("FRONTEND_ORIGIN", "http://frontend.local"))

    @app.after_request
    def cors(response):
        response.headers["Access-Control-Allow-Origin"] = app.config["FRONTEND_ORIGIN"]
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return response

    @app.route("/v1/<path:path>", methods=["OPTIONS"])
    def options(path): return Response(status=204)

    @app.get("/healthz")
    def healthz(): return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        """Expose the gateway only once its authentication and chat routes work."""
        try:
            auth = requests.get(f"{app.config['AUTH_URL']}/readyz", timeout=5)
            conversations = requests.get(f"{app.config['CONVERSATION_URL']}/readyz", timeout=5)
            auth.raise_for_status()
            conversations.raise_for_status()
        except requests.RequestException as error:
            return jsonify(status="not ready", error=str(error)), 503
        return jsonify(status="ready")

    def proxy_auth(path):
        response = requests.post(f"{app.config['AUTH_URL']}{path}", json=request.get_json(silent=True) or {}, timeout=10)
        return Response(response.content, response.status_code, content_type="application/json")

    @app.post("/v1/auth/register")
    def register(): return proxy_auth("/v1/auth/register")

    @app.post("/v1/auth/login")
    def login(): return proxy_auth("/v1/auth/login")

    def current_user():
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "): return None
        response = requests.post(f"{app.config['AUTH_URL']}/v1/auth/verify", json={"token": header[7:]}, timeout=10)
        return response.json().get("user_id") if response.ok else None

    @app.post("/v1/chat")
    def chat():
        user_id = current_user()
        if not user_id: return jsonify(error="authentication required"), 401
        body = request.get_json(silent=True) or {}
        conversation_id = body.get("conversation_id") or "default"
        response = requests.post(f"{app.config['CONVERSATION_URL']}/v1/conversations/{conversation_id}/chat", headers={"X-User-ID": user_id}, json=body, timeout=130)
        return Response(response.content, response.status_code, content_type="application/json")

    @app.get("/v1/conversations/<conversation_id>/messages")
    def history(conversation_id):
        user_id = current_user()
        if not user_id: return jsonify(error="authentication required"), 401
        response = requests.get(f"{app.config['CONVERSATION_URL']}/v1/conversations/{conversation_id}/messages", headers={"X-User-ID": user_id}, timeout=10)
        return Response(response.content, response.status_code, content_type="application/json")

    return app


app = create_app()
