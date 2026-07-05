"""Tiny OpenRouter client. All LLM calls in the app go through here."""

import httpx
from django.conf import settings


class OpenRouterError(RuntimeError):
    pass


def chat(prompt: str, model: str, *, temperature: float = 0.2, max_tokens: int = 1200) -> str:
    """Send a single-message chat completion to OpenRouter and return the text.

    Raises a clear error if the API key is missing or the request fails.
    """
    api_key = settings.OPENROUTER_API_KEY
    if not api_key:
        raise OpenRouterError(
            "OPENROUTER_API_KEY is not set. Copy .env.example to .env and add your key."
        )

    url = f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        # Optional attribution headers used by OpenRouter.
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "Manual QA Demo",
    }
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except httpx.HTTPStatusError as exc:
        raise OpenRouterError(
            f"OpenRouter returned {exc.response.status_code}: {exc.response.text[:300]}"
        ) from exc
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise OpenRouterError(f"OpenRouter request failed: {exc}") from exc
