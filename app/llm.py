"""Optional AI help for lists the built-in parser can't make sense of.

Off unless ANTHROPIC_API_KEY is set. Without a key the app works exactly
the same and the header shows "AI parsing: key not set". AI guesses are
always added in orange, so the shopkeeper confirms them.
"""
from __future__ import annotations

import json
import os

import httpx

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-haiku-5-5"
_PLACEHOLDERS = ("your-", "xxx", "changeme", "placeholder")


def _key() -> str:
    k = (os.environ.get("ANTHROPIC_API_KEY") or "").strip()
    return "" if not k or any(p in k.lower() for p in _PLACEHOLDERS) else k


def enabled() -> bool:
    return bool(_key())


def status() -> str:
    return "on" if enabled() else "key not set"


def _prompt(text: str, items: list[dict]) -> str:
    catalog = "\n".join(
        f'{it["id"]}: {it["name"]} (sold per {it["unit"]}); also called {", ".join(it["aliases"][:8])}'
        for it in items)
    return (
        "A shopkeeper in India is reading out a customer's list, in Telugu, Hindi or English, "
        "often mixed. Match each item the customer wants to this catalog.\n\n"
        f"Catalog (id: name):\n{catalog}\n\n"
        f'What was said: "{text}"\n\n'
        'Reply with only a JSON array, for example [{"item_id": 3, "qty": 2, "unit": "kg"}]. '
        "Use the units kg, g, litre, ml, packet, piece, dozen or bunch. Leave out anything that "
        "isn't in the catalog. Reply [] if nothing matches.")


def extract_items(text: str, items: list[dict], timeout: float = 8.0) -> list | None:
    """Ask the model which catalog items were meant. Returns None on any failure."""
    k = _key()
    if not k:
        return None
    body = {"model": os.environ.get("AI_MODEL") or DEFAULT_MODEL, "max_tokens": 400,
            "messages": [{"role": "user", "content": _prompt(text, items)}]}
    headers = {"x-api-key": k, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        res = httpx.post(API_URL, json=body, headers=headers, timeout=timeout)
        res.raise_for_status()
        out = "".join(b.get("text", "") for b in res.json().get("content", []) if b.get("type") == "text")
        out = out.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        data = json.loads(out)
        return data if isinstance(data, list) else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
