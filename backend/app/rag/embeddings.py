import os

import httpx

from app.config import BACKEND_ROOT, get_settings

os.environ.setdefault("FASTEMBED_CACHE_PATH", str(BACKEND_ROOT / ".cache" / "fastembed"))

_model = None


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    if settings.embedding_provider == "openai":
        return _openai_embed(texts, settings.openai_embedding_model)
    vectors = _local_model().embed(texts)
    return [_as_floats(vector) for vector in vectors]


def embed_query(text: str) -> list[float]:
    settings = get_settings()
    if settings.embedding_provider == "openai":
        return _openai_embed([text], settings.openai_embedding_model)[0]
    vectors = list(_local_model().query_embed([text]))
    return _as_floats(vectors[0])


def _local_model():
    global _model
    if _model is None:
        from fastembed import TextEmbedding

        _model = TextEmbedding(get_settings().embedding_model)
    return _model


def _as_floats(vector) -> list[float]:
    return [float(value) for value in vector]


def _openai_embed(texts: list[str], model: str) -> list[list[float]]:
    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is required when EMBEDDING_PROVIDER=openai")
    response = httpx.post(
        settings.openai_base_url.rstrip("/") + "/embeddings",
        headers={"Authorization": f"Bearer {settings.openai_api_key}"},
        json={"model": model, "input": texts},
        timeout=60,
    )
    response.raise_for_status()
    rows = sorted(response.json()["data"], key=lambda item: item["index"])
    return [row["embedding"] for row in rows]
