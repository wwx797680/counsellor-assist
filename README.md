# Counsellor Assist

Internal desk for an education consultancy. An admin uploads handbooks. A counsellor asks a question and gets an answer taken only from those files, with the page it came from. Counsellors also record student enquiries and follow each one until it is closed.

## Setup

You need Python 3.12, Node.js 22, and MongoDB 7 (MongoDB 5 or newer is enough, because the stats use `$dateTrunc`).

From the repository root, in PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
# start MongoDB so it is listening on localhost:27017
.\.venv\Scripts\python seed.py
.\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The Vite dev server proxies `/api` to the API on port 8000.

| Role | Email | Password |
|---|---|---|
| Admin | admin@example.com | Admin123! |
| Counsellor | sara.rahman@example.com | Counsellor123! |
| Counsellor | omar.haddad@example.com | Counsellor123! |

`seed.py` deletes and rebuilds users, documents, chunks, conversations, and enquiries in the configured database. It then embeds the four files in `sample_data/`.

Checks:

```powershell
cd backend
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python ..\eval\run_eval.py
```

## Architecture

```text
React (Vite, TypeScript)
  login · documents · ask · enquiries · dashboard
        │  JWT
        ▼
FastAPI
  auth · documents · chat · enquiries · stats
        │
        ├── MongoDB     users, documents, chunks, conversations, enquiries
        ├── background  extract text, chunk, embed, mark ready or failed
        └── providers   embeddings and the LLM, chosen only by environment variables
```

Upload returns as soon as the file is stored. A background task moves the document from `pending` to `processing`, then to `ready` or `failed` with the reason. The document list polls while any file is still in progress.

Roles are on the JWT. The interface hides upload and delete from counsellors, and `POST /documents` and `DELETE /documents/{id}` reject a counsellor token with 403.

## Data model

Five collections. A record that is always read with its parent is embedded. A record that is searched, embedded, or deleted on its own is its own collection.

**users** — referenced by id from enquiries, documents, and conversations.

```json
{
  "email": "sara.rahman@example.com",
  "name": "Sara Rahman",
  "password_hash": "$2b$12$...",
  "role": "counsellor",
  "created_at": "2026-11-23T12:00:00+00:00"
}
```

**documents** — the row the list screen polls. The file bytes live on disk, not in MongoDB.

```json
{
  "filename": "student-visa-checklist.md",
  "stored_name": "6740f0....md",
  "status": "ready",
  "error": null,
  "page_count": 4,
  "chunk_count": 4,
  "uploaded_by": "6740aa...",
  "created_at": "2026-11-23T12:00:00+00:00",
  "updated_at": "2026-11-23T12:00:05+00:00"
}
```

**chunks** — separate from the document so a delete, a re-embed, or a vector scan does not rewrite the document. The embedding is stored on the chunk. Deleting the document deletes these rows, which deletes the vectors.

```json
{
  "document_id": "6740f0...",
  "document_name": "student-visa-checklist.md",
  "page": 2,
  "section": "Medical fitness test",
  "chunk_index": 1,
  "text": "The medical fitness test is done after the student lands...",
  "embedding": [0.012, -0.084]
}
```

**conversations** — a counsellor thread is short and is always loaded whole, so messages are embedded. Each assistant message stores the passages it actually cited.

```json
{
  "user_id": "6740aa...",
  "title": "Which documents do I need for the entry permit?",
  "updated_at": "2026-11-23T12:10:00+00:00",
  "messages": [
    {"role": "user", "content": "Which documents do I need for the entry permit?", "sources": []},
    {"role": "assistant", "content": "...", "refused": false, "sources": [{"document": "student-visa-checklist.md", "page": 1, "snippet": "..."}]}
  ]
}
```

**enquiries** — notes and status changes are shown only with that student, so they are embedded. The counsellor is a reference (`assigned_counsellor_id`) plus a copied name so the table can render without a second query.

```json
{
  "student_name": "Aisha Khan",
  "email": "aisha.khan0@example.com",
  "phone": "+971 50 200 1000",
  "nationality": "India",
  "course": "BSc Computer Science",
  "intake": "September 2027",
  "status": "applied",
  "assigned_counsellor_id": "6740aa...",
  "assigned_counsellor_name": "Sara Rahman",
  "notes": [
    {"author_id": "6740aa...", "author_name": "Sara Rahman", "text": "Sent the tuition table.", "created_at": "2026-10-02T09:00:00+00:00"}
  ],
  "status_history": [
    {"status": "new", "changed_at": "2026-10-01T09:00:00+00:00", "changed_by": "6740aa..."},
    {"status": "applied", "changed_at": "2026-10-18T09:00:00+00:00", "changed_by": "6740aa..."}
  ],
  "created_at": "2026-10-01T09:00:00+00:00",
  "updated_at": "2026-10-18T09:00:00+00:00"
}
```

Status is one of: `new`, `contacted`, `documents pending`, `applied`, `visa in process`, `closed`.

### Indexes

| Index | What it is for |
|---|---|
| `users.email` unique | Login lookup |
| `documents.status`, `documents.created_at` | The document list and the processing poll |
| `chunks.document_id` | Delete and filtered retrieval |
| `conversations (user_id, updated_at desc)` | One user's threads, newest first |
| `enquiries.status` | Status filter and the status aggregation |
| `enquiries.course` | Course filter and top courses |
| `enquiries.nationality` | Nationality filter |
| `enquiries.assigned_counsellor_id` | Counsellor filter |
| `enquiries.created_at` | Date range, sort, and the weekly aggregation |
| `enquiries.student_name`, `enquiries.email` | Name and email search |

Name and email search is a case-insensitive partial match (`Sara` finds `Sara Rahman`). At a few hundred enquiries that regex is the right behaviour for a counsellor. The equality filters above are the ones the list query uses.

### Pagination

`GET /enquiries` uses skip and limit (`page`, `page_size`). The screen is numbered pages, and this collection is hundreds of rows, not millions. A cursor is the better choice once the list is large or keeps moving while someone is paging. That is a later change, not this one.

### Stats

`GET /stats/enquiries` is one aggregation with `$facet`:

- count of enquiries in each status
- enquiries created per week for the last 8 weeks (a new enquiry means one that was opened that week, whatever status it has since moved to)
- top 5 courses
- average days from the earliest `new` event to the earliest `applied` event, only for enquiries that have an `applied` event

Empty weeks are filled in after the aggregation so the chart always has 8 columns. The counts themselves come from MongoDB.

## RAG

Sample handbooks in `sample_data/` are fictional (Gulf Horizon University) and include made-up fees, deadlines, and office hours. Markdown pages are separated with `<<<PAGE>>>`. PDFs keep the page number from the file.

**Chunking.** 500 tokens, 80 tokens of overlap. A token is estimated as 4 characters. These pages are short policy sections. 500 tokens usually keeps one page in one chunk, which makes the citation the page the counsellor can open. The overlap is there for a section that runs longer than 500 tokens: the next chunk repeats the tail of the previous one so a rule on the boundary is not cut in half. `tests/test_requirements.py` builds a long page and checks that every piece keeps the original page number.

**Embeddings.** `EMBEDDING_PROVIDER=local` uses FastEmbed `BAAI/bge-small-en-v1.5`, with the query prefix applied only to the question. `EMBEDDING_PROVIDER=openai` uses `OPENAI_EMBEDDING_MODEL` instead. No application code changes.

**LLM.** `LLM_PROVIDER` is `extractive`, `openai`, `groq`, `ollama`, or `gemini`. Extractive is the default so the demo and the eval run without an API key: the answer is the sentences from the supporting passage. Set a key and the provider name to switch to a hosted model. The prompt, in `app/rag/answer.py`, tells the model to answer only from the passages and to cite them as `[c1]`. If it replies `NOT_IN_DOCUMENTS`, or cites nothing the API can tie back to a passage, the response is a refusal.

**Retrieval.** Top 5 chunks by cosine similarity over the embeddings stored in MongoDB. A question about the application fee, or about what a fee is charged for, also lifts the page that contains “has an application fee of”, because the refund pages otherwise outrank the page that defines the fee. The stored score stays the cosine. This is an exact scan, not MongoDB Atlas Vector Search. The corpus is four short handbooks, so a scan is exact and runs on a laptop with no cloud index to create. The trade-off is that it will not stay fast past a few thousand chunks. Atlas Vector Search on the same `chunks` collection is the upgrade, and the metadata is already in MongoDB.

**Grounding.** Similarity alone does not refuse well here, because every page is about the same university, so an unrelated question still scores above 0.55. A specific word from the question (six letters or more, ignoring words like "happens" and "required") still has to appear in the retrieved text. Shared stems count, so "withdraws" matches "withdrawal". If a word such as "parking" or "airline" is missing, the assistant refuses. A retrieved page is not an answer by itself. The reply uses one page, and only the sentences that state the requested fact: an amount question needs the figure, an office-hours question needs a clock time, a visa question is not answered from the admission-file page, and a diploma question is not answered from a page that never says diploma. If no sentence states the fact, the assistant refuses. The citation is those sentences.

**Follow-ups.** Without an LLM, a short next question is searched together with the previous question, with the new wording first. "and what about diploma students?" after an entry-permit question retrieves the diploma visa page. With an LLM configured, that rewrite is done by the model instead, and the heuristic remains the fallback.

## Evaluation

`eval/questions.json` has 14 answerable questions, each with the document and page, and 4 questions the handbooks do not answer (parking permit, an Abu Dhabi campus, a missed flight, the capital of the UAE).

From `python eval/run_eval.py` after seeding:

```text
Retrieval: correct page in top 5 for 14/14 answerable questions (100%).
Refusal: 4/4 unanswerable questions were refused.
```

Retrieval is "was the right page somewhere in the top 5". It does not mean the top hit was always that page. The answer step then drops passages that do not contain the question's specific words, which is why the cited page matches the handbook even when a neighbouring page scored higher.

## Tests

Pytest covers the paths a reviewer is likely to poke, not the whole surface:

- login returns a token and a role, and a bad password is 401 in the shared error shape
- a counsellor token gets 403 on upload and delete
- enquiry search, pagination, notes (author and time), and status history
- the stats aggregation's new-to-applied average ignores an enquiry that never reached `applied`, and the weekly series has 8 points
- PDF and Markdown extraction keep page numbers, and a long page splits without losing its page
- deleting a document deletes its chunks
- a nearby page does not support a question whose specific word is absent
- one counsellor cannot read another counsellor's conversation
- a PDF with no text layer is marked failed and leaves no chunks

## Assumptions

- The brief asks for one admin and one counsellor. The seed also creates Omar Haddad, a second counsellor, so the "assigned counsellor" filter has two people to choose from.
- Enquiry search is a partial, case-insensitive match on name or email.
- "New enquiries per week" means enquiries created that week, not enquiries whose current status is still `new`.

## Known problems

- Document processing uses FastAPI background tasks in the API process. If the process stops mid-file, a document can sit on `processing`.
- The default answers quote the supporting sentences. A hosted LLM, set with `LLM_PROVIDER` and a key, writes the same facts in a smoother sentence. The refusal rule stays in front of the model either way.
- Vector search scans every chunk embedding. That is the right call for this corpus and the wrong call for a large one.
- The name and email search does not use a text index. Partial names matter more here than whole-word search.

## Another week

1. A worker that picks up `pending` files and retries anything stuck on `processing`.
2. MongoDB Atlas Vector Search, then hybrid keyword plus vector search, with the eval script run before and after.
3. Stream the answer into the chat.
4. A CI job that runs pytest on every push.
5. `docker compose up` and a deployed URL.

## AI tools

Cursor's coding agent (Grok) was used to build this repository: the API, the React screens, the sample handbooks, the tests, and the eval run. The schema, the refusal rule, and the screen behaviour were checked against the assignment.

## Hours

Total development hours: [ENTER YOUR ACTUAL HOURS BEFORE SUBMISSION]

Count reading, review, and the recording, not only the time the editor was open.
