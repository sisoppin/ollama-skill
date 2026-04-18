import io
import json
from unittest.mock import patch, MagicMock

from skill_router.ollama_client import chat, embed

def _fake_resp(payload: dict):
    resp = MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    resp.__enter__.return_value = resp
    resp.__exit__.return_value = False
    return resp

def test_chat_sends_expected_payload_and_returns_content():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": "hello"}})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        out = chat(model="llama3.1", system="sys", user="u",
                   host="http://localhost:11434")

    assert out == "hello"
    assert captured["url"] == "http://localhost:11434/api/chat"
    assert captured["body"]["model"] == "llama3.1"
    assert captured["body"]["stream"] is False
    assert captured["body"]["messages"][0] == {"role": "system", "content": "sys"}
    assert captured["body"]["messages"][1] == {"role": "user", "content": "u"}

def test_embed_sends_to_embeddings_endpoint():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"embedding": [0.1, 0.2, 0.3]})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        v = embed("hello", model="nomic-embed-text", host="http://localhost:11434")

    assert v == [0.1, 0.2, 0.3]
    assert captured["url"].endswith("/api/embeddings")
    assert captured["body"] == {"model": "nomic-embed-text", "prompt": "hello"}

def test_chat_passes_format_schema():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": "{}"}})

    schema = {"type": "object", "properties": {"x": {"type": "string"}}}
    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        chat(model="m", system="s", user="u", host="http://x", format=schema)
    assert captured["body"]["format"] == schema

def test_chat_omits_format_when_none():
    captured = {}
    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _fake_resp({"message": {"content": ""}})

    with patch("skill_router.ollama_client.urlopen", side_effect=fake_urlopen):
        chat(model="m", system="s", user="u", host="http://x")
    assert "format" not in captured["body"]
