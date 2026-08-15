from unittest.mock import Mock, patch

from src.app import create_app


def test_healthz():
    client = create_app().test_client()
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_chat_rejects_missing_prompt():
    response = create_app().test_client().post("/v1/chat", json={})
    assert response.status_code == 400


@patch("src.app.requests.post")
def test_chat_proxies_prompt_to_ollama(post):
    ollama_response = Mock()
    ollama_response.json.return_value = {"model": "llama3.2", "response": "Hello!"}
    ollama_response.raise_for_status.return_value = None
    post.return_value = ollama_response

    response = create_app().test_client().post("/v1/chat", json={"prompt": "Hello"})

    assert response.status_code == 200
    assert response.json == {"model": "llama3.2", "response": "Hello!"}
    assert post.call_args.kwargs["json"]["stream"] is False
