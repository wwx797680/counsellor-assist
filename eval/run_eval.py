"""Run the retrieval and refusal checks against the ingested sample documents.

Usage, from the repository root, after seed.py has embedded the sample files:

    backend\\.venv\\Scripts\\python eval\\run_eval.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.rag.answer import compose_answer  # noqa: E402
from app.rag.retrieve import retrieve  # noqa: E402


def main() -> None:
    payload = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))
    k = int(payload["k"])
    questions = payload["questions"]
    answerable = [item for item in questions if item["answerable"]]
    unanswerable = [item for item in questions if not item["answerable"]]

    page_hits = 0
    print(f"Top-{k} page hits")
    for item in answerable:
        found = retrieve(item["question"], k=k)
        hit = any(chunk["document"] == item["document"] and chunk["page"] == item["page"] for chunk in found)
        page_hits += int(hit)
        top = ", ".join(f"{chunk['document']} p{chunk['page']} ({chunk['score']:.2f})" for chunk in found[:3]) or "none"
        mark = "hit" if hit else "miss"
        print(f"  [{mark}] {item['id']}: {top}")

    refusals = 0
    print("Unanswerable questions")
    for item in unanswerable:
        found = retrieve(item["question"], k=k)
        answer, _sources, refused = compose_answer(item["question"], [], found)
        refusals += int(refused)
        mark = "refused" if refused else "answered"
        preview = answer.replace("\n", " ")[:110]
        print(f"  [{mark}] {item['id']}: {preview}")

    page_rate = 100 * page_hits / len(answerable) if answerable else 0
    print()
    print(f"Retrieval: correct page in top {k} for {page_hits}/{len(answerable)} answerable questions ({page_rate:.0f}%).")
    print(f"Refusal: {refusals}/{len(unanswerable)} unanswerable questions were refused.")


if __name__ == "__main__":
    main()
