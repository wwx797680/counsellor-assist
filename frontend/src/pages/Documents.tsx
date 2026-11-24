import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { deleteDocument, listDocuments, uploadDocument } from "../api";
import { formatWhen, pillClass } from "../format";
import type { DocumentRow } from "../types";

export function DocumentsPage() {
  const queryClient = useQueryClient();
  const documents = useQuery({
    queryKey: ["documents"],
    queryFn: listDocuments,
    refetchInterval: (query) => {
      const rows = query.state.data;
      if (rows?.some((row) => row.status === "pending" || row.status === "processing")) return 1500;
      return false;
    },
  });
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [pendingDelete, setPendingDelete] = useState<DocumentRow | null>(null);

  async function onFile(file: File | undefined) {
    if (!file) return;
    setError("");
    setProgress(0);
    try {
      await uploadDocument(file, setProgress);
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setProgress(null);
    }
  }

  async function confirmDelete() {
    if (!pendingDelete) return;
    try {
      await deleteDocument(pendingDelete.id);
      setPendingDelete(null);
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
      setPendingDelete(null);
    }
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">Admin</p>
          <h1>Reference documents</h1>
        </div>
      </header>
      <label className="upload-box">
        <input
          type="file"
          accept=".pdf,.md,.markdown,application/pdf,text/markdown"
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = "";
            void onFile(file);
          }}
        />
        <strong>Upload a PDF or Markdown handbook</strong>
        <span>Parsing and embedding continue after the upload finishes. This list updates on its own.</span>
        {progress !== null && (
          <span className="progress">
            <span style={{ width: `${progress}%` }} />
            <em>{progress}%</em>
          </span>
        )}
      </label>
      {error && <p className="form-error">{error}</p>}
      {documents.isLoading && <p className="muted">Loading documents…</p>}
      {documents.isError && <p className="form-error">{documents.error.message}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>File</th>
              <th>Status</th>
              <th>Pages</th>
              <th>Chunks</th>
              <th>Updated</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {documents.data?.map((document) => (
              <tr key={document.id}>
                <td>{document.filename}</td>
                <td>
                  <span className={pillClass(document.status)}>{document.status}</span>
                  {document.error && <small className="row-error">{document.error}</small>}
                </td>
                <td>{document.page_count ?? "—"}</td>
                <td>{document.status === "ready" ? document.chunk_count : "—"}</td>
                <td>{formatWhen(document.updated_at)}</td>
                <td>
                  <button type="button" className="ghost danger" onClick={() => setPendingDelete(document)}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {documents.data?.length === 0 && (
              <tr>
                <td colSpan={6} className="muted">
                  No documents yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {pendingDelete && (
        <div className="modal-back" role="dialog" aria-modal="true">
          <div className="modal">
            <h2>Delete this document?</h2>
            <p>
              {pendingDelete.filename} will be removed with its chunks and embeddings. Later answers cannot cite it.
            </p>
            <div className="modal-actions">
              <button type="button" className="ghost" onClick={() => setPendingDelete(null)}>
                Cancel
              </button>
              <button type="button" className="danger" onClick={() => void confirmDelete()}>
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
