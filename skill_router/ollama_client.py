"""The only module that speaks HTTP to Ollama."""
from __future__ import annotations
import json
from urllib.request import Request, urlopen
from urllib.error import URLError

def chat(model: str, system: str, user: str, host: str,
         timeout: int = 120, format: dict | str | None = None) -> str:
    payload: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        "stream": False,
    }
    if format is not None:
        payload["format"] = format
    req = Request(
        f"{host.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except URLError as e:
        return f"[Ollama connection failed: {e}. Is it running on {host}?]"
    return data.get("message", {}).get("content", "[empty response]")

def embed(text: str, *, model: str = "nomic-embed-text",
          host: str = "http://localhost:11434", timeout: int = 60) -> list[float]:
    payload = {"model": model, "prompt": text}
    req = Request(
        f"{host.rstrip('/')}/api/embeddings",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["embedding"]
