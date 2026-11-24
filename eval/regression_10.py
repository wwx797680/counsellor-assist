"""Ask the ten counsellor questions through retrieval and the answer step.

Run from backend/ with the project virtualenv. This uses the seeded
counsellor_assist database and the local embedding model. It does not change
eval/questions.json.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.rag.answer import compose_answer
from app.rag.retrieve import retrieve

CHECKS = [
    {
        "question": "What documents are required for a UAE student visa?",
        "document": "student-visa-checklist.md",
        "page": 1,
        "includes": ["passport"],
        "excludes": ["IELTS"],
        "refused": False,
    },
    {
        "question": "What is the application deadline for the September intake?",
        "document": "gulf-horizon-admissions-guide.md",
        "page": 1,
        "includes": ["14 March 2027"],
        "excludes": ["28 April 2027"],
        "refused": False,
    },
    {
        "question": "How much is the university application fee?",
        "document": None,
        "page": None,
        "includes": ["350"],
        "excludes": ["1,150"],
        "refused": False,
    },
    {
        "question": "Is the application fee refundable?",
        "document": None,
        "page": None,
        "includes": ["refund"],
        "excludes": [],
        "refused": False,
    },
    {
        "question": "When should a student complete the medical test?",
        "document": "student-visa-checklist.md",
        "page": 2,
        "includes": ["14 days"],
        "excludes": [],
        "refused": False,
    },
    {
        "question": "What documents are required for diploma students?",
        "document": "student-visa-checklist.md",
        "page": 3,
        "includes": ["Consent 4B"],
        "excludes": ["IELTS certificate"],
        "refused": False,
    },
    {
        "question": "What is the accommodation deposit?",
        "document": "accommodation-faq.md",
        "page": 2,
        "includes": ["1,500"],
        "excludes": ["not part of this refund"],
        "refused": False,
    },
    {
        "question": "What are the university office hours?",
        "document": "gulf-horizon-admissions-guide.md",
        "page": 1,
        "includes": ["08:30", "15:30"],
        "excludes": ["Al Sufouh", "Maple House"],
        "refused": False,
    },
    {
        "question": "How long does the admission process take?",
        "document": None,
        "page": None,
        "includes": [],
        "excludes": ["1,150", "entry permit"],
        "refused": True,
    },
    {
        "question": "What happens if a student's visa is rejected?",
        "document": None,
        "page": None,
        "includes": ["refund"],
        "excludes": [],
        "refused": False,
    },
    {
        "question": "What is the application fee, and is it refundable?",
        "document": "gulf-horizon-admissions-guide.md",
        "page": 2,
        "includes": ["350", "degree application", "never refunded", "before the file is reviewed"],
        "excludes": ["also not refunded", "1,150"],
        "refused": False,
    },
    {
        "question": "Is the AED 350 application fee refundable?",
        "document": None,
        "page": None,
        "includes": ["350", "refund"],
        "excludes": ["150", "biometrics"],
        "refused": False,
    },
    {
        "question": "What is the AED 350 fee charged for?",
        "document": "gulf-horizon-admissions-guide.md",
        "page": 2,
        "includes": ["350", "degree application"],
        "excludes": ["also not refunded"],
        "refused": False,
    },
    {
        "question": "What is the campus library fee charged for?",
        "document": None,
        "page": None,
        "includes": [],
        "excludes": ["350", "library card"],
        "refused": True,
    },
]


def main() -> int:
    failed = 0
    for item in CHECKS:
        found = retrieve(item["question"], k=5)
        answer, sources, refused = compose_answer(item["question"], [], found)
        problems = []
        if refused != item["refused"]:
            problems.append(f"refused={refused}")
        lowered = answer.lower()
        for needle in item["includes"]:
            if needle.lower() not in lowered:
                problems.append(f"missing {needle}")
        for needle in item["excludes"]:
            if needle.lower() in lowered:
                problems.append(f"unexpected {needle}")
        if item["document"] is not None:
            if not sources or sources[0]["document"] != item["document"] or sources[0]["page"] != item["page"]:
                problems.append("wrong citation")
        for source in sources:
            if answer and source.get("used_text") and not any(
                part and part in source["used_text"] for part in answer.split(". ")
            ):
                problems.append("citation does not contain the answer")
                break
        status = "PASS" if not problems else "FAIL"
        if problems:
            failed += 1
        cited = ", ".join(f"{source['document']} p{source['page']}" for source in sources) or "none"
        print(f"[{status}] {item['question']}")
        print(f"  answer: {answer}")
        print(f"  sources: {cited}")
        if problems:
            print(f"  problems: {', '.join(problems)}")
    print(f"\n{len(CHECKS) - failed}/{len(CHECKS)} questions passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
