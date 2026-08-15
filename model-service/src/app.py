"""Internal model adapter for the locally running Ollama server."""
import os
import requests
from flask import Flask, jsonify, request


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(OLLAMA_BASE_URL=os.getenv("OLLAMA_BASE_URL", "http://host.docker.internal:11434").rstrip("/"), OLLAMA_MODEL=os.getenv("OLLAMA_MODEL", "llama3.2"), OLLAMA_TIMEOUT=int(os.getenv("OLLAMA_TIMEOUT", "120")))

    @app.get("/healthz")
    def healthz(): return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        try:
            requests.get(f"{app.config['OLLAMA_BASE_URL']}/api/tags", timeout=5).raise_for_status()
        except requests.RequestException as error:
            return jsonify(status="not ready", error=str(error)), 503
        return jsonify(status="ready")

    @app.post("/v1/generate")
    def generate():
        body = request.get_json(silent=True) or {}
        prompt = body.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip(): return jsonify(error="prompt is required"), 400
        payload = {"model": body.get("model", app.config["OLLAMA_MODEL"]), "prompt": prompt, "stream": False}
        try:
            response = requests.post(f"{app.config['OLLAMA_BASE_URL']}/api/generate", json=payload, timeout=app.config["OLLAMA_TIMEOUT"])
            response.raise_for_status()
            result = response.json()
        except (requests.RequestException, ValueError) as error:
            return jsonify(error="Ollama request failed", detail=str(error)), 502
        return jsonify(model=result.get("model", payload["model"]), response=result.get("response", ""))

    return app


app = create_app()
