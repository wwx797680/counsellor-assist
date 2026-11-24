"""Grounding checks for the ten counsellor questions.

These tests call the answer step with the handbook pages. They do not call an
embedding model or a generative model. A separate test mocks the LLM call.
`eval/regression_10.py` runs the same questions through retrieval.
"""

from pathlib import Path

from app.config import get_settings
from app.rag.answer import PURPOSE_GAP, REFUSAL, compose_answer
from app.rag.retrieve import _application_fee_bonus

ROOT = Path(__file__).resolve().parents[2] / "sample_data"


def page(name: str, number: int) -> str:
    return (ROOT / name).read_text(encoding="utf-8").split("<<<PAGE>>>")[number - 1]


def chunk(name: str, number: int, score: float) -> dict:
    return {
        "text": page(name, number),
        "score": score,
        "page": number,
        "document": name,
        "chunk_id": f"{name}-{number}",
        "document_id": name,
    }


def test_office_hours_returns_the_clock_not_the_address_or_housing():
    answer, sources, refused = compose_answer(
        "What are the university office hours?",
        [],
        [
            chunk("gulf-horizon-admissions-guide.md", 1, 0.599),
            chunk("accommodation-faq.md", 2, 0.592),
            chunk("accommodation-faq.md", 1, 0.572),
        ],
    )
    assert not refused
    assert "08:30" in answer and "15:30" in answer
    assert "Al Sufouh" not in answer
    assert "Maple House" not in answer
    assert "72 hours" not in answer
    assert [(item["document"], item["page"]) for item in sources] == [
        ("gulf-horizon-admissions-guide.md", 1)
    ]
    assert "08:30" in sources[0]["used_text"]


def test_accommodation_deposit_returns_the_amount_not_the_refund_exclusion():
    answer, sources, refused = compose_answer(
        "What is the accommodation deposit?",
        [],
        [
            chunk("fee-and-refund-policy.md", 3, 0.90),
            chunk("accommodation-faq.md", 2, 0.706),
        ],
    )
    assert not refused
    assert "1,500" in answer
    assert "not part of this refund" not in answer
    assert [(item["document"], item["page"]) for item in sources] == [("accommodation-faq.md", 2)]
    assert "1,500" in sources[0]["used_text"]


def test_admission_duration_is_refused_when_no_process_length_is_written():
    answer, sources, refused = compose_answer(
        "How long does the admission process take?",
        [],
        [
            chunk("student-visa-checklist.md", 1, 0.709),
            chunk("student-visa-checklist.md", 4, 0.694),
            chunk("fee-and-refund-policy.md", 3, 0.675),
            chunk("gulf-horizon-admissions-guide.md", 4, 0.661),
        ],
    )
    assert refused
    assert answer == REFUSAL
    assert sources == []


def test_visa_documents_are_not_mixed_with_the_admission_file():
    answer, sources, refused = compose_answer(
        "What documents are required for a UAE student visa?",
        [],
        [
            chunk("gulf-horizon-admissions-guide.md", 4, 0.90),
            chunk("student-visa-checklist.md", 1, 0.751),
            chunk("student-visa-checklist.md", 3, 0.691),
        ],
    )
    assert not refused
    assert "passport" in answer.lower()
    assert "IELTS" not in answer
    assert "admission file" not in answer.lower()
    assert [(item["document"], item["page"]) for item in sources] == [("student-visa-checklist.md", 1)]


def test_diploma_documents_stay_on_the_diploma_page():
    answer, sources, refused = compose_answer(
        "What documents are required for diploma students?",
        [],
        [
            chunk("gulf-horizon-admissions-guide.md", 4, 0.90),
            chunk("gulf-horizon-admissions-guide.md", 3, 0.80),
            chunk("student-visa-checklist.md", 3, 0.759),
        ],
    )
    assert not refused
    assert "Consent 4B" in answer
    assert "IELTS certificate" not in answer
    assert [(item["document"], item["page"]) for item in sources] == [("student-visa-checklist.md", 3)]


def test_repeated_sentence_is_quoted_once():
    text = "The AED 350 application fee is not refunded. The AED 350 application fee is not refunded."
    answer, sources, refused = compose_answer(
        "Is the application fee refundable?",
        [],
        [
            {
                "text": text,
                "score": 0.8,
                "page": 3,
                "document": "fee-and-refund-policy.md",
                "chunk_id": "fee-3",
                "document_id": "fee",
            }
        ],
    )
    assert not refused
    assert answer.lower().count("not refunded") == 1
    assert len(sources) == 1


def test_visa_rejection_is_not_refused_just_because_the_question_says_happens():
    answer, sources, refused = compose_answer(
        "What happens if a student's visa is rejected?",
        [],
        [
            chunk("student-visa-checklist.md", 1, 0.90),
            chunk("fee-and-refund-policy.md", 3, 0.70),
        ],
    )
    assert not refused
    assert "not refunded" in answer.lower() or "100 percent" in answer.lower()
    assert sources[0]["document"] == "fee-and-refund-policy.md"
    assert sources[0]["page"] == 3
    assert "rejected" in sources[0]["used_text"].lower()


def test_quiet_hours_question_still_returns_quiet_hours():
    answer, sources, refused = compose_answer(
        "What are the quiet hours in student housing?",
        [],
        [
            chunk("gulf-horizon-admissions-guide.md", 1, 0.80),
            chunk("accommodation-faq.md", 2, 0.76),
        ],
    )
    assert not refused
    assert "22:00" in answer and "07:00" in answer
    assert "08:30" not in answer
    assert sources[0]["page"] == 2
    assert sources[0]["document"] == "accommodation-faq.md"


def test_september_deadline_stays_on_the_deadline_sentence():
    answer, sources, refused = compose_answer(
        "What is the application deadline for the September intake?",
        [],
        [
            chunk("gulf-horizon-admissions-guide.md", 1, 0.84),
            chunk("gulf-horizon-admissions-guide.md", 4, 0.70),
        ],
    )
    assert not refused
    assert "14 March 2027" in answer
    assert "28 April 2027" not in answer
    assert sources[0]["document"] == "gulf-horizon-admissions-guide.md"
    assert sources[0]["page"] == 1


def test_application_fee_is_the_stated_amount():
    answer, sources, refused = compose_answer(
        "How much is the university application fee?",
        [],
        [
            chunk("student-visa-checklist.md", 4, 0.80),
            chunk("gulf-horizon-admissions-guide.md", 2, 0.78),
            chunk("fee-and-refund-policy.md", 1, 0.75),
        ],
    )
    assert not refused
    assert "350" in answer
    assert "1,150" not in answer
    assert "350" in sources[0]["used_text"]


def test_application_fee_refund_answer_says_it_is_not_refunded():
    answer, sources, refused = compose_answer(
        "Is the application fee refundable?",
        [],
        [
            chunk("fee-and-refund-policy.md", 2, 0.85),
            chunk("student-visa-checklist.md", 4, 0.79),
        ],
    )
    assert not refused
    assert "not refunded" in answer.lower() or "never refunded" in answer.lower()
    assert "350" in sources[0]["used_text"] or "not refunded" in sources[0]["used_text"].lower()


def test_application_fee_answer_states_the_charge_and_that_it_is_not_refunded():
    answer, sources, refused = compose_answer(
        "What is the application fee, and is it refundable?",
        [],
        [
            chunk("fee-and-refund-policy.md", 3, 0.90),
            chunk("student-visa-checklist.md", 4, 0.88),
            chunk("gulf-horizon-admissions-guide.md", 2, 0.55),
        ],
    )
    assert not refused
    assert "350" in answer
    assert "degree application" in answer.lower()
    assert "never refunded" in answer.lower()
    assert "before the file is reviewed" in answer.lower()
    assert "also not refunded" not in answer.lower()
    assert "1,150" not in answer
    assert [(item["document"], item["page"]) for item in sources] == [("gulf-horizon-admissions-guide.md", 2)]
    assert "350" in sources[0]["used_text"]
    assert "never refunded" in sources[0]["used_text"].lower()


def test_stated_application_fee_refund_does_not_quote_a_different_fee():
    answer, sources, refused = compose_answer(
        "Is the AED 350 application fee refundable?",
        [],
        [
            chunk("student-visa-checklist.md", 4, 0.90),
            chunk("fee-and-refund-policy.md", 3, 0.80),
        ],
    )
    assert not refused
    assert "350" in answer
    assert "not refunded" in answer.lower() or "never refunded" in answer.lower()
    assert "150" not in answer
    assert "biometrics" not in answer.lower()
    assert "350" in sources[0]["used_text"]


def test_application_fee_purpose_comes_from_the_definition_page():
    answer, sources, refused = compose_answer(
        "What is the AED 350 fee charged for?",
        [],
        [
            chunk("student-visa-checklist.md", 4, 0.90),
            chunk("fee-and-refund-policy.md", 3, 0.85),
            chunk("gulf-horizon-admissions-guide.md", 2, 0.50),
        ],
    )
    assert not refused
    assert "degree application" in answer.lower()
    assert "350" in answer
    assert "also not refunded" not in answer.lower()
    assert sources[0]["document"] == "gulf-horizon-admissions-guide.md"
    assert sources[0]["page"] == 2


def test_fee_whose_purpose_is_not_documented_is_not_invented():
    only_refund = {
        "text": "The library card fee of AED 75 is not refunded.",
        "score": 0.8,
        "page": 2,
        "document": "library.md",
        "chunk_id": "library-2",
        "document_id": "library",
    }
    answer, sources, refused = compose_answer("What is the library card fee charged for?", [], [only_refund])
    assert not refused
    assert answer == PURPOSE_GAP
    assert sources == []
    assert "75" not in answer

    combined, cited, combined_refused = compose_answer(
        "What is the library card fee, and is it refundable?",
        [],
        [only_refund],
    )
    assert not combined_refused
    assert combined.startswith(PURPOSE_GAP)
    assert "not refunded" in combined.lower()
    assert cited[0]["used_text"] == "The library card fee of AED 75 is not refunded."


def test_application_fee_bonus_does_not_apply_to_a_visa_charge_question():
    definition = "Every degree application has an application fee of AED 350."
    refund_only = "The AED 350 application fee is not refunded either."
    assert _application_fee_bonus("What is the application fee, and is it refundable?", definition) == 0.26
    assert _application_fee_bonus("What is the AED 350 fee charged for?", definition) == 0.26
    assert _application_fee_bonus("What is the application fee, and is it refundable?", refund_only) == 0.0
    assert (
        _application_fee_bonus(
            "If the visa is rejected, is the visa processing charge refunded?",
            definition,
        )
        == 0.0
    )


def test_medical_test_answer_is_the_timing_after_arrival():
    answer, sources, refused = compose_answer(
        "When should a student complete the medical test?",
        [],
        [
            chunk("student-visa-checklist.md", 2, 0.75),
            chunk("accommodation-faq.md", 4, 0.63),
        ],
    )
    assert not refused
    assert "14 days" in answer
    assert sources[0]["document"] == "student-visa-checklist.md"
    assert sources[0]["page"] == 2
    assert "14 days" in sources[0]["used_text"]


def test_llm_path_refuses_and_keeps_only_a_citation_that_was_used(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    get_settings.cache_clear()
    seen = {}

    def fake_complete(system: str, user: str) -> str:
        seen["system"] = system
        return "NOT_IN_DOCUMENTS"

    monkeypatch.setattr("app.rag.answer.complete", fake_complete)
    try:
        pages = [chunk("gulf-horizon-admissions-guide.md", 1, 0.9)]
        answer, sources, refused = compose_answer(
            "What is the application deadline for the September intake?",
            [],
            pages,
        )
        assert refused and answer == REFUSAL and sources == []
        assert "Do not mix admission-file requirements with visa requirements" in seen["system"]

        def cited(system: str, user: str) -> str:
            return "The September 2027 application deadline is 14 March 2027 at 17:00 GST. [c1]"

        monkeypatch.setattr("app.rag.answer.complete", cited)
        answer, sources, refused = compose_answer(
            "What is the application deadline for the September intake?",
            [],
            pages,
        )
        assert not refused
        assert sources[0]["page"] == 1
        assert "14 March 2027" in answer

        def bad_citation(system: str, user: str) -> str:
            return "The campus has a parking permit. [c9]"

        monkeypatch.setattr("app.rag.answer.complete", bad_citation)
        answer, sources, refused = compose_answer(
            "What is the application deadline for the September intake?",
            [],
            pages,
        )
        assert refused and sources == []
    finally:
        get_settings.cache_clear()
