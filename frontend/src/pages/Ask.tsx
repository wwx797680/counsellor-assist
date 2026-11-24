import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, useState } from "react";
import { ask, getConversation, listConversations, listDocuments } from "../api";
import type { Source } from "../types";

export function AskPage() {
  const queryClient = useQueryClient();
  const conversations = useQuery({ queryKey: ["conversations"], queryFn: listConversations });
  const documents = useQuery({ queryKey: ["documents"], queryFn: listDocuments });
  const [activeId, setActiveId] = useState<string | null>(null);
  const thread = useQuery({
    queryKey: ["conversation", activeId],
    queryFn: () => getConversation(activeId as string),
    enabled: Boolean(activeId),
  });
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [passage, setPassage] = useState<Source | null>(null);
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const ready = (documents.data ?? []).filter((document) => document.status === "ready");

  function toggleDocument(id: string) {
    setSelectedDocs((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || pending) return;
    setPending(true);
    setError("");
    try {
      const result = await ask({
        question,
        conversation_id: activeId ?? undefined,
        document_ids: selectedDocs.length ? selectedDocs : undefined,
      });
      setDraft("");
      setActiveId(result.conversation_id);
      await queryClient.invalidateQueries({ queryKey: ["conversations"] });
      await queryClient.invalidateQueries({ queryKey: ["conversation", result.conversation_id] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "The question could not be sent");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="ask">
      <aside className="thread-list">
        <button
          type="button"
          onClick={() => {
            setActiveId(null);
            setPassage(null);
          }}
        >
          New question
        </button>
        {conversations.data?.map((conversation) => (
          <button
            type="button"
            key={conversation.id}
            className={conversation.id === activeId ? "thread active" : "thread"}
            onClick={() => {
              setActiveId(conversation.id);
              setPassage(null);
            }}
          >
            <strong>{conversation.title}</strong>
            <small>{conversation.message_count} messages</small>
          </button>
        ))}
        {conversations.data?.length === 0 && <p className="muted">No conversations yet.</p>}
      </aside>
      <section className="thread-view">
        <div className="messages">
          {thread.data?.messages.map((message, index) => (
            <article key={`${message.created_at}-${index}`} className={`bubble ${message.role}`}>
              <p>{message.content}</p>
              {message.refused && <span className="refused-tag">Not in the documents</span>}
              {message.sources.length > 0 && (
                <div className="sources">
                  {message.sources.map((source) => (
                    <button type="button" key={source.chunk_id} onClick={() => setPassage(source)}>
                      {source.document} · p.{source.page}
                    </button>
                  ))}
                </div>
              )}
            </article>
          ))}
          {!activeId && !pending && <p className="muted empty-ask">Ask about visas, fees, housing, or admissions.</p>}
          {pending && <article className="bubble assistant">Looking through the handbooks…</article>}
          {error && <p className="form-error">{error}</p>}
        </div>
        <form className="composer" onSubmit={onSubmit}>
          {ready.length > 0 && (
            <div className="doc-filter">
              <span>Limit the search</span>
              {ready.map((document) => (
                <label key={document.id}>
                  <input
                    type="checkbox"
                    checked={selectedDocs.includes(document.id)}
                    onChange={() => toggleDocument(document.id)}
                  />
                  {document.filename}
                </label>
              ))}
            </div>
          )}
          <div className="composer-row">
            <textarea
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Which documents do I need for the entry permit?"
              rows={3}
            />
            <button type="submit" disabled={pending || draft.trim().length < 2}>
              {pending ? "Asking…" : "Ask"}
            </button>
          </div>
        </form>
      </section>
      {passage && (
        <aside className="passage">
          <button type="button" className="ghost" onClick={() => setPassage(null)}>
            Close
          </button>
          <p className="eyebrow">
            {passage.document} · page {passage.page}
          </p>
          <h2>Passage used in the answer</h2>
          <p className="score">Match {passage.score.toFixed(2)}</p>
          <blockquote>{passage.passage}</blockquote>
        </aside>
      )}
    </div>
  );
}
