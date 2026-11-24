from app.config import get_settings


def estimate_tokens(text: str) -> int:
    """Approximate token count. English policy text is close to 4 characters per token."""
    return max(1, len(text) // 4)


def chunk_pages(pages: list[dict], chunk_tokens: int | None = None, overlap_tokens: int | None = None) -> list[dict]:
    settings = get_settings()
    limit = chunk_tokens or settings.chunk_tokens
    overlap = overlap_tokens if overlap_tokens is not None else settings.chunk_overlap_tokens
    chunks = []
    index = 0
    for page in pages:
        windows = _windows(page["text"], limit, overlap)
        for window in windows:
            chunks.append(
                {
                    "page": page["page"],
                    "section": _section_title(window),
                    "text": window.strip(),
                    "chunk_index": index,
                }
            )
            index += 1
    return chunks


def _windows(text: str, limit: int, overlap: int) -> list[str]:
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    if not paragraphs:
        paragraphs = [text.strip()]
    windows: list[str] = []
    current: list[str] = []
    current_tokens = 0
    for paragraph in paragraphs:
        if estimate_tokens(paragraph) > limit:
            if current:
                windows.append("\n\n".join(current))
                current = []
                current_tokens = 0
            windows.extend(_hard_split(paragraph, limit, overlap))
            continue
        paragraph_tokens = estimate_tokens(paragraph)
        if current and current_tokens + paragraph_tokens > limit:
            windows.append("\n\n".join(current))
            current = _overlap_tail(current, overlap)
            current_tokens = sum(estimate_tokens(part) for part in current)
        current.append(paragraph)
        current_tokens += paragraph_tokens
    if current:
        windows.append("\n\n".join(current))
    return [window for window in windows if window.strip()]


def _overlap_tail(paragraphs: list[str], overlap: int) -> list[str]:
    if overlap <= 0:
        return []
    kept: list[str] = []
    total = 0
    for paragraph in reversed(paragraphs):
        kept.insert(0, paragraph)
        total += estimate_tokens(paragraph)
        if total >= overlap:
            break
    return kept


def _hard_split(paragraph: str, limit: int, overlap: int) -> list[str]:
    words = paragraph.split()
    chunks = []
    start = 0
    while start < len(words):
        piece: list[str] = []
        tokens = 0
        cursor = start
        while cursor < len(words):
            word_tokens = estimate_tokens(words[cursor] + " ")
            if piece and tokens + word_tokens > limit:
                break
            piece.append(words[cursor])
            tokens += word_tokens
            cursor += 1
        chunks.append(" ".join(piece))
        if cursor >= len(words):
            break
        overlap_words = max(1, overlap // 2)
        start = max(cursor - overlap_words, start + 1)
    return chunks


def _section_title(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()
    return ""
