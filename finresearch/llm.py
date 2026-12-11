"""Minimal client for a local Ollama server, asking for JSON replies."""

import json
import os
import urllib.request

MODEL = os.environ.get("FINRESEARCH_MODEL", "qwen2.5:3b")
URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")


def ollama(system: str, prompt: str, timeout: float = 600) -> dict:
    """Return the model's reply as a dict, or {} if it is not a JSON object."""
    body = {
        "model": MODEL,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 700},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    request = urllib.request.Request(
        f"{URL}/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        content = json.load(response)["message"]["content"]
    try:
        reply = json.loads(content)
    except json.JSONDecodeError:
        return {}
    return reply if isinstance(reply, dict) else {}
