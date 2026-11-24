FOLLOWUP_PREFIXES = (
    "and ",
    "and,",
    "what about",
    "how about",
    "same for",
    "does that",
    "is that",
    "what if",
    "then ",
    "also ",
)


def standalone_question(question: str, prior_user_questions: list[str]) -> str:
    """Turn a short follow-up into a query that still contains the earlier topic.

    Used when no LLM is configured. The latest wording stays first so words like
    "diploma students" are not drowned out by the previous question.
    """
    cleaned = question.strip()
    if not prior_user_questions:
        return cleaned
    lowered = cleaned.lower()
    short = len(cleaned.split()) <= 12
    looks_like_followup = short or lowered.startswith(FOLLOWUP_PREFIXES)
    if not looks_like_followup:
        return cleaned
    previous = prior_user_questions[-1].strip()
    return f"{cleaned} {previous}"
