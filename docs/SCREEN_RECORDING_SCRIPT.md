# Screen recording script

This is a speaking script for a 5 to 8 minute walkthrough. It is not a recording. Record it yourself in Loom or on your phone, then share the link with the submission.

Have these ready before you press record:

- MongoDB running on localhost:27017
- API on http://127.0.0.1:8000
- The app on http://localhost:5173
- The four handbooks already seeded, so the document list is not empty
- `backend/app/rag/answer.py` and `eval/run_eval.py` open in the editor for the code section

Speak in your own words. The timings are a guide, not a script you have to hit exactly.

## 1. Overview and architecture (about 45 seconds)

Open the README architecture diagram.

Say that Counsellor Assist is an internal desk for an education consultancy. An admin uploads handbooks. A counsellor asks a question and gets an answer taken only from those files, with the page. Counsellors also track a student enquiry until it is closed.

Point at the diagram: React talks to FastAPI with a JWT. FastAPI stores users, documents, chunks, conversations, and enquiries in MongoDB. Upload returns immediately. A background task extracts text, chunks it, embeds it, and marks the document ready or failed.

## 2. Admin login and document upload (about 45 seconds)

Open the login screen. Sign in as admin@example.com with the password from the README.

Open Documents. The four seeded handbooks should already be ready, with page counts and chunk counts.

Upload one extra Markdown file, or a small PDF, and point at the progress percent. Say that the request returns as soon as the file is stored, and parsing continues after that.

## 3. Document processing status (about 30 seconds)

Stay on the document list. Do not refresh the page yourself. The status moves from pending to processing, then to ready. If you have a blank PDF prepared, upload it and show the failed status and the error under the file name. Say that a failed file does not keep chunks.

## 4. A question and its citation (about 70 seconds)

Open Ask. Ask: "What is the application fee, and is it refundable?"

Read the answer: the fee is AED 350 for every degree application, it is paid before the file is reviewed, and it is never refunded.

Click the source. Show the passage, the document name, and page 2 of the admissions guide. Say that the citation is the sentences used in the answer, not a neighbouring page that merely shared a word.

Ask a follow-up in the same thread: "and what about diploma students?" The reply stays on fees. It quotes the fee policy: the visa charge is AED 1,150 for degree students and AED 980 for diploma students.

## 5. Enquiry (about 60 seconds)

Open Enquiries. Show the seeded list. Change a filter, for example nationality or status, and point at the browser address bar. The filter is in the URL, so the view can be bookmarked.

Open one enquiry. Add a short note and change the status to contacted. Show the note with your name and time, and the status history underneath.

Create a new enquiry only if time remains. Show that the form asks for the student, the course, the intake, and the assigned counsellor before it saves.

## 6. Dashboard (about 40 seconds)

Open Dashboard. Show the count for each status, the bar chart of new enquiries over the last eight weeks, the top courses, and the average days from new to applied.

Say these numbers come from one MongoDB aggregation, not from adding the rows up in Python.

## 7. Roles (about 40 seconds)

Sign out. Sign in as sara.rahman@example.com.

Show that Documents is not in the navigation. If you type /documents, the app sends you back to the dashboard.

Say that the API also rejects a counsellor token on upload and delete with 403, which is covered by a backend test.

## 8. RAG and evaluation (about 70 seconds)

Switch to the editor. Open `backend/app/rag/answer.py` and show, briefly, that retrieval, sentence selection, and the prompt are in this project rather than hidden behind one library call.

Open `eval/questions.json`. Say there are 18 questions, 14 with an expected document and page, and 4 that the handbooks cannot answer.

Open the README evaluation section and read the last numbers you actually reproduced: correct page in the top 5, and how many unanswerable questions were refused. If you have not rerun the script on this machine, say so and run `eval/run_eval.py` on camera instead of quoting an old number.

## 9. Limits and what you would do next (about 40 seconds)

Say three limits, then stop:

- The default answers quote the handbook sentences. A hosted model is a config change, and the refusal rule stays in front of it.
- If the API process stops while a file is processing, that file can stay on processing.
- Vector search scans the stored embeddings. That is exact for four short handbooks and is the wrong shape for a large corpus.

Point at the README "Another week" list: a real worker, Atlas Vector Search, streaming, CI, and Docker. Say Docker was left until after the required submission pieces.

Stop the recording. The video is not part of this repository until you upload it and put the link in the submission email.
