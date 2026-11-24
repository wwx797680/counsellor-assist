import re

from app.config import get_settings
from app.rag.llm import complete

REFUSAL = "The uploaded documents do not contain an answer to that question."
PURPOSE_GAP = "The uploaded documents do not state what that fee is charged for."
CITATION_PATTERN = re.compile(r"\[c(\d+)\]", re.IGNORECASE)
STOPWORDS = {
    "about",
    "after",
    "also",
    "and",
    "applies",
    "apply",
    "are",
    "before",
    "been",
    "can",
    "charged",
    "could",
    "does",
    "during",
    "for",
    "from",
    "have",
    "how",
    "into",
    "just",
    "need",
    "only",
    "happen",
    "happens",
    "required",
    "should",
    "student",
    "students",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "they",
    "this",
    "what",
    "when",
    "where",
    "which",
    "will",
    "with",
    "would",
    "your",
}


def compose_answer(question: str, history: list[dict], chunks: list[dict]) -> tuple[str, list[dict], bool]:
    """Return answer text, the passages it used, and whether the question was refused."""
    chosen = select_supporting_chunks(question, chunks)
    if not chosen:
        limitation = _fee_purpose_limitation(question, chunks)
        if limitation is not None:
            return limitation
        return REFUSAL, [], True
    if get_settings().llm_provider == "extractive":
        return _extractive(question, chosen)
    system, user = build_prompt(question, history, chosen)
    raw = complete(system, user)
    if raw.strip().upper().startswith("NOT_IN_DOCUMENTS"):
        return REFUSAL, [], True
    cited = cited_chunks(raw, chosen)
    if not cited:
        cited = chunks_overlapping_answer(raw, chosen)
    if not cited:
        return REFUSAL, [], True
    return _clean_answer(raw), cited, False


def build_prompt(question: str, history: list[dict], chunks: list[dict]) -> tuple[str, str]:
    system = (
        "You are Counsellor Assist for an education consultancy. "
        "Answer the exact question and nothing beside it. Use only the numbered passages. "
        "A passage that shares a word with the question is not an answer unless it states the requested fact. "
        "Do not mix admission-file requirements with visa requirements. "
        "Do not mix diploma-specific rules with general rules. "
        "Do not repeat a sentence. Do not add facts from general knowledge. "
        "If asked what a fee is for and whether it is refundable, answer both parts from the passages. "
        "If the passages do not say what a fee is charged for, say so. Do not invent a purpose. "
        "If the passages do not state the requested fact, reply with exactly NOT_IN_DOCUMENTS. "
        "After every claim, cite the passage you used, such as [c1]. Do not cite a passage you did not use."
    )
    passage_blocks = []
    for index, chunk in enumerate(chunks, start=1):
        body = chunk.get("used_text") or chunk["text"]
        passage_blocks.append(
            f"[c{index}] {chunk['document']}, page {chunk['page']}\n{body}"
        )
    history_lines = []
    for message in history[-6:]:
        role = "Counsellor" if message["role"] == "user" else "Assistant"
        history_lines.append(f"{role}: {message['content']}")
    history_block = "\n".join(history_lines) if history_lines else "None"
    user = (
        f"Conversation so far:\n{history_block}\n\n"
        f"Passages:\n\n" + "\n\n".join(passage_blocks) + f"\n\nQuestion: {question}"
    )
    return system, user


def select_supporting_chunks(question: str, chunks: list[dict]) -> list[dict]:
    """Keep passages that can actually support the question.

    Cosine similarity on a small handbook set still ranks an unrelated question
    above the cutoff, because every page is about the same university. A specific
    word from the question, such as "parking" or "airline", has to appear in the
    retrieved text. Shared stems count, so "withdraws" matches "withdrawal".
    """
    if not chunks or max(chunk["score"] for chunk in chunks) < get_settings().min_similarity:
        return []
    question_terms = _content_terms(question)
    long_terms = {term for term in question_terms if len(term) >= 6}
    per_chunk = [_content_terms(chunk["text"]) for chunk in chunks]
    vocabulary: set[str] = set()
    for terms in per_chunk:
        vocabulary |= terms
    if any(not _stem_hit(term, vocabulary) for term in long_terms):
        return []
    fee_evidence = _pick_fee_evidence(question, chunks)
    if fee_evidence is not None:
        return fee_evidence
    evidence = _pick_evidence(question, chunks)
    if not evidence:
        return []
    selected = []
    for chunk, sentences in evidence:
        chosen = dict(chunk)
        chosen["used_text"] = " ".join(sentences)
        selected.append(chosen)
    return selected


def _stem_hit(term: str, vocabulary: set[str]) -> bool:
    if term in vocabulary:
        return True
    if len(term) < 6:
        return False
    prefix = term[:6]
    return any(len(word) >= 6 and (word.startswith(prefix) or term.startswith(word[:6])) for word in vocabulary)


def _content_terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if word not in STOPWORDS and len(word) > 3}


def cited_chunks(answer: str, chunks: list[dict]) -> list[dict]:
    indexes = []
    for match in CITATION_PATTERN.finditer(answer):
        number = int(match.group(1))
        if number not in indexes:
            indexes.append(number)
    selected = []
    for number in indexes:
        if 1 <= number <= len(chunks):
            selected.append(chunks[number - 1])
    return selected


def chunks_overlapping_answer(answer: str, chunks: list[dict]) -> list[dict]:
    plain = CITATION_PATTERN.sub(" ", answer)
    answer_terms = _terms(plain)
    if not answer_terms:
        return []
    selected = []
    for chunk in chunks:
        overlap = answer_terms & _terms(chunk.get("used_text") or chunk["text"])
        numbers = set(re.findall(r"\d[\d,]*", plain)) & set(re.findall(r"\d[\d,]*", chunk.get("used_text") or chunk["text"]))
        if len(overlap) >= 4 or (numbers and len(overlap) >= 2):
            selected.append(chunk)
    return selected


def _extractive(question: str, chunks: list[dict]) -> tuple[str, list[dict], bool]:
    parts: list[str] = []
    used: list[dict] = []
    seen: set[str] = set()
    for chunk in chunks:
        text = " ".join(chunk.get("used_text", "").split())
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        parts.append(text)
        used.append(chunk)
    if not parts:
        return REFUSAL, [], True
    return " ".join(parts), used, False


def _pick_fee_evidence(question: str, chunks: list[dict]) -> list[dict] | None:
    """Choose fee sentences that answer the parts actually asked.

    Returns None when this is not a fee-definition question, so the normal
    selector still runs. Returns an empty list when the fee is mentioned but
    no sentence says what it is charged for.
    """
    roles = _fee_roles(question)
    if not roles:
        return None
    grouped: list[tuple[dict, list[tuple[str, str]]]] = []
    for chunk in chunks:
        tagged = []
        for sentence in _sentences(chunk["text"]):
            role = _fee_sentence_role(question, sentence, chunk["text"])
            if role is not None:
                tagged.append((role, sentence))
        if tagged:
            grouped.append((chunk, tagged))
    if not grouped:
        return None

    def covers(tagged: list[tuple[str, str]]) -> int:
        present = {role for role, _sentence in tagged}
        if "both" in present:
            present.update({"purpose", "refund", "amount"})
        if "identity" in present:
            present.update({"purpose", "amount"})
        return sum(1 for role in roles if role in present)

    def has_purpose(tagged: list[tuple[str, str]]) -> bool:
        present = {role for role, _sentence in tagged}
        return bool(present & {"identity", "purpose", "both"})

    if "purpose" in roles and not any(has_purpose(tagged) for _chunk, tagged in grouped):
        return []
    best_cover = max(covers(tagged) for _chunk, tagged in grouped)
    if best_cover == 0:
        return None
    chunk, tagged = max(grouped, key=lambda item: (covers(item[1]), item[0]["score"]))
    chosen = _sentences_for_roles(tagged, roles)
    if not chosen:
        return [] if "purpose" in roles else None
    picked = dict(chunk)
    picked["used_text"] = " ".join(chosen)
    return [picked]


def _fee_purpose_limitation(question: str, chunks: list[dict]) -> tuple[str, list[dict], bool] | None:
    roles = _fee_roles(question)
    if not roles or "purpose" not in roles:
        return None
    refund_sentence = None
    refund_chunk = None
    fee_mentioned = False
    for chunk in chunks:
        for sentence in _sentences(chunk["text"]):
            role = _fee_sentence_role(question, sentence, chunk["text"])
            if role is None and not _mentions_asked_fee(question, sentence, chunk["text"]):
                continue
            fee_mentioned = True
            if role == "refund" and refund_sentence is None:
                refund_sentence = sentence
                refund_chunk = chunk
    if not fee_mentioned:
        return None
    if "refund" in roles and refund_sentence is not None and refund_chunk is not None:
        cited = dict(refund_chunk)
        cited["used_text"] = refund_sentence
        return f"{PURPOSE_GAP} {refund_sentence}", [cited], False
    return PURPOSE_GAP, [], False


def _fee_roles(question: str) -> set[str] | None:
    lowered = question.lower()
    if "deposit" in lowered or "processing charge" in lowered or "visa processing" in lowered:
        return None
    if not re.search(r"\b(fee|fees)\b", lowered):
        return None
    roles: set[str] = set()
    if re.search(r"\brefund", lowered):
        roles.add("refund")
    if "charged for" in lowered or re.search(r"\bwhat is\b", lowered):
        roles.add("purpose")
    if re.search(r"\bhow much\b", lowered):
        roles.add("amount")
    return roles or None


def _fee_sentence_role(question: str, sentence: str, chunk_text: str) -> str | None:
    if not _mentions_asked_fee(question, sentence, chunk_text):
        return None
    lowered = sentence.lower()
    refund = re.search(r"\brefund", lowered) is not None
    identity = re.search(r"\bhas an application fee\b", lowered) is not None
    purpose = re.search(r"\bpaid\b|\bbefore the file is reviewed\b", lowered) is not None
    if identity and not refund:
        return "identity"
    if purpose and refund:
        return "both"
    if purpose:
        return "purpose"
    if refund:
        return "refund"
    return None


def _mentions_asked_fee(question: str, sentence: str, chunk_text: str = "") -> bool:
    lowered_question = question.lower()
    lowered_sentence = sentence.lower()
    amounts = [amount for amount in re.findall(r"\d[\d,]*", lowered_question) if len(amount) >= 3]
    names_the_fee = "application fee" in lowered_sentence or lowered_sentence.startswith("the fee is ")
    if "application fee" in lowered_question:
        return names_the_fee or any(amount in sentence for amount in amounts)
    if amounts:
        if any(amount in sentence for amount in amounts):
            return True
        return names_the_fee and any(amount in chunk_text for amount in amounts)
    name_terms = {
        term
        for term in _content_terms(lowered_question)
        if term not in {"fee", "fees", "charge", "charged"} and len(term) >= 5
    }
    if not name_terms:
        return False
    sentence_terms = _content_terms(sentence)
    return any(term in lowered_sentence or _stem_hit(term, sentence_terms) for term in name_terms)


def _sentences_for_roles(tagged: list[tuple[str, str]], roles: set[str]) -> list[str]:
    chosen: list[str] = []
    for role, sentence in tagged:
        useful = (
            (role in {"identity", "purpose", "both"} and roles & {"purpose", "amount"})
            or (role in {"refund", "both"} and "refund" in roles)
        )
        if useful and sentence not in chosen:
            chosen.append(sentence)
        if len(chosen) == 2:
            break
    return _dedupe(chosen)


def _pick_evidence(question: str, chunks: list[dict]) -> list[tuple[dict, list[str]]]:
    """Keep the first retrieved passage that actually states the requested fact.

    Retrieval is already ordered by similarity. Later passages are not added,
    because that is what glued an admission list onto a visa list and a refund
    sentence onto a deposit question.
    """
    kind = _question_kind(question)
    matches: list[tuple[dict, list[str]]] = []
    for chunk in chunks:
        if not _chunk_in_scope(question, chunk["text"]):
            continue
        sentences = [
            sentence
            for sentence in _sentences(chunk["text"])
            if _sentence_supports(question, sentence, kind)
        ]
        sentences = _dedupe(sentences)
        if not sentences:
            continue
        if kind == "amount":
            ranked = sorted(
                enumerate(sentences),
                key=lambda item: (_overlap_score(question, item[1]), -item[0]),
                reverse=True,
            )
            sentences = [ranked[0][1]]
        elif kind == "fact":
            ranked = sorted(sentences, key=lambda sentence: _overlap_score(question, sentence), reverse=True)
            best = [sentence for sentence in ranked if _overlap_score(question, sentence) > 0][:2]
            sentences = [sentence for sentence in sentences if sentence in best]
        elif kind == "documents":
            sentences = sentences[:4]
        else:
            sentences = sentences[:2]
        if sentences:
            matches.append((chunk, sentences))
    if not matches:
        return []
    distinctive = [
        term
        for term in _content_terms(question)
        if len(term) >= 6 and term not in {"document", "documents"}
    ]
    asks_documents = "document" in question.lower()

    def rank(item: tuple[dict, list[str]]) -> tuple:
        terms = _content_terms(" ".join(item[1]))
        hits = sum(1 for term in distinctive if _stem_hit(term, terms))
        document_page = 1 if asks_documents and "document" in item[0]["text"].lower() else 0
        return (hits, document_page, item[0]["score"])

    chunk, sentences = max(matches, key=rank)
    return [(chunk, sentences)]


def _question_kind(question: str) -> str:
    lowered = question.lower()
    if "hour" in lowered and "how long" not in lowered:
        return "hours"
    if re.search(r"\bwhen\b", lowered):
        return "timing"
    if re.search(r"\bhow long\b", lowered) or re.search(r"\bhow many\s+(working\s+)?(days|weeks|months)\b", lowered):
        return "duration"
    if re.search(r"\bdocuments?\b", lowered):
        return "documents"
    if _asks_for_amount(lowered):
        return "amount"
    return "fact"


def _asks_for_amount(lowered: str) -> bool:
    if re.search(r"\b(refund|refunded|refundable)\b", lowered):
        return False
    if re.search(r"\bhow much\b", lowered):
        return True
    return bool(
        re.search(r"\b(deposit|fee|fees|tuition|charge|cost)\b", lowered)
        and re.search(r"\b(what|which)\b", lowered)
    )


def _chunk_in_scope(question: str, text: str) -> bool:
    lowered = text.lower()
    if _asks_visa(question) and "visa" not in lowered and "entry permit" not in lowered:
        return False
    if _asks_diploma(question) and "diploma" not in lowered:
        return False
    return True


def _asks_visa(question: str) -> bool:
    lowered = question.lower()
    return "visa" in lowered or "entry permit" in lowered


def _asks_diploma(question: str) -> bool:
    return "diploma" in question.lower()


def _sentence_supports(question: str, sentence: str, kind: str) -> bool:
    lowered = sentence.lower()
    if kind == "hours":
        has_clock = re.search(r"\d{1,2}:\d{2}", sentence) is not None
        if "quiet" in question.lower():
            return has_clock and "quiet hour" in lowered
        if "quiet hour" in lowered:
            return False
        names_an_office = any(word in lowered for word in ("hour", "office", "counter", "admissions", "finance"))
        return has_clock and names_an_office
    if kind == "timing":
        has_time = re.search(
            r"\d+\s+(working\s+)?(day|days|week|weeks|month|months)|\d{1,2}:\d{2}|\b(before|after)\b",
            lowered,
        )
        return has_time is not None and _overlap_score(question, sentence) > 0
    if kind == "amount":
        has_amount = re.search(r"\bAED\b|\d", sentence, flags=re.IGNORECASE) is not None
        return has_amount and _overlap_score(question, sentence) > 0
    if kind == "duration":
        has_duration = re.search(r"\d+\s+(working\s+)?(day|days|week|weeks|month|months)", lowered) is not None
        if not has_duration or _overlap_score(question, sentence) == 0:
            return False
        if "process" in question.lower():
            return "process" in lowered and "admission" in lowered
        return True
    if kind == "documents":
        if "admission file" in lowered and "visa" not in lowered and "entry permit" not in lowered:
            return False
        return any(re.search(marker, lowered) for marker in DOCUMENT_MARKERS)
    return _overlap_score(question, sentence) > 0


def _dedupe(sentences: list[str]) -> list[str]:
    kept: list[str] = []
    for sentence in sentences:
        folded = " ".join(sentence.lower().split())
        if any(folded in previous or previous in folded for previous in (" ".join(item.lower().split()) for item in kept)):
            continue
        kept.append(sentence)
    return kept


DOCUMENT_MARKERS = (
    r"\bpassport\b",
    r"\bphotograph\b",
    r"\boffer letter\b",
    r"\btranscripts?\b",
    r"\bconsent\b",
    r"\bielts\b",
    r"\bportfolio\b",
    r"\bpink sheet\b",
)


def _sentences(text: str) -> list[str]:
    pieces: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            stripped = stripped[2:].strip()
        if stripped[-1:] not in ".!?":
            stripped += "."
        pieces.append(stripped)
    parts = re.split(r"(?<=[.!?])\s+", " ".join(pieces))
    return [part.strip() for part in parts if part.strip()]


def _overlap_score(question: str, sentence: str) -> int:
    return len(_terms(question) & _terms(sentence))


def _terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if word not in STOPWORDS and len(word) > 2}


def _clean_answer(answer: str) -> str:
    lines = [line for line in answer.splitlines() if not line.strip().upper().startswith("SOURCES:")]
    return "\n".join(lines).strip()


def snippet(text: str, limit: int = 280) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"
