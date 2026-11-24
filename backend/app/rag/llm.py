import httpx

from app.config import get_settings


def complete(system: str, user: str) -> str:
    settings = get_settings()
    provider = settings.llm_provider
    if provider == "gemini":
        return _gemini(system, user)
    return _openai_compatible(system, user)


def _openai_compatible(system: str, user: str) -> str:
    settings = get_settings()
    provider = settings.llm_provider
    if provider == "groq":
        base_url = "https://api.groq.com/openai/v1"
        api_key = settings.groq_api_key
        model = settings.llm_model or "llama-3.3-70b-versatile"
    elif provider == "ollama":
        base_url = settings.ollama_base_url
        api_key = "ollama"
        model = settings.llm_model or "llama3.2"
    else:
        base_url = settings.openai_base_url
        api_key = settings.openai_api_key
        model = settings.llm_model or "gpt-4o-mini"
    if provider != "ollama" and not api_key:
        raise RuntimeError(f"An API key is required for LLM_PROVIDER={provider}")
    response = httpx.post(
        base_url.rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"].strip()


def _gemini(system: str, user: str) -> str:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")
    model = settings.llm_model or "gemini-2.0-flash"
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={settings.gemini_api_key}"
    )
    response = httpx.post(
        url,
        json={
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0},
        },
        timeout=60,
    )
    response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    return "".join(part.get("text", "") for part in parts).strip()
