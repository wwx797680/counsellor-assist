import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, ReactNode, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { createEnquiry, getEnquiry, listCounsellors, updateEnquiry } from "../api";
import { formatWhen, pillClass } from "../format";
import { useAuth } from "../session";

const STATUSES = ["new", "contacted", "documents pending", "applied", "visa in process", "closed"];

type FormState = {
  student_name: string;
  email: string;
  phone: string;
  nationality: string;
  course: string;
  intake: string;
  status: string;
  assigned_counsellor_id: string;
};

const EMPTY: FormState = {
  student_name: "",
  email: "",
  phone: "",
  nationality: "",
  course: "",
  intake: "September 2027",
  status: "new",
  assigned_counsellor_id: "",
};

export function EnquiryEditor({ mode }: { mode: "new" | "edit" }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { session } = useAuth();
  const counsellors = useQuery({ queryKey: ["counsellors"], queryFn: listCounsellors });
  const existing = useQuery({
    queryKey: ["enquiry", id],
    queryFn: () => getEnquiry(id as string),
    enabled: mode === "edit" && Boolean(id),
  });
  const [form, setForm] = useState<FormState>(EMPTY);
  const [note, setNote] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (mode === "edit" && existing.data) {
      setForm({
        student_name: existing.data.student_name,
        email: existing.data.email,
        phone: existing.data.phone,
        nationality: existing.data.nationality,
        course: existing.data.course,
        intake: existing.data.intake,
        status: existing.data.status,
        assigned_counsellor_id: existing.data.assigned_counsellor_id,
      });
    }
  }, [existing.data, mode]);

  useEffect(() => {
    if (mode === "new" && session?.role === "counsellor" && session.id) {
      setForm((current) => ({ ...current, assigned_counsellor_id: current.assigned_counsellor_id || session.id }));
    }
  }, [mode, session]);

  function setField(key: keyof FormState, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function validate() {
    const next: Record<string, string> = {};
    if (form.student_name.trim().length < 2) next.student_name = "Enter the student's name.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) next.email = "Enter a valid email.";
    if (form.phone.trim().length < 7) next.phone = "Enter a phone number.";
    if (form.nationality.trim().length < 2) next.nationality = "Enter a nationality.";
    if (form.course.trim().length < 2) next.course = "Enter a course.";
    if (form.intake.trim().length < 2) next.intake = "Enter an intake, such as September 2027.";
    if (!form.assigned_counsellor_id) next.assigned_counsellor_id = "Choose a counsellor.";
    return next;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const next = validate();
    setErrors(next);
    if (Object.keys(next).length) return;
    setPending(true);
    setMessage("");
    try {
      if (mode === "new") {
        const created = await createEnquiry(form);
        await queryClient.invalidateQueries({ queryKey: ["enquiries"] });
        navigate(`/enquiries/${created.id}`);
        return;
      }
      await updateEnquiry(id as string, form);
      await queryClient.invalidateQueries({ queryKey: ["enquiry", id] });
      await queryClient.invalidateQueries({ queryKey: ["enquiries"] });
      await queryClient.invalidateQueries({ queryKey: ["stats"] });
      setMessage("Enquiry saved.");
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Save failed");
    } finally {
      setPending(false);
    }
  }

  async function addNote(event: FormEvent) {
    event.preventDefault();
    if (!id || note.trim().length < 2) return;
    setPending(true);
    setMessage("");
    try {
      await updateEnquiry(id, { note: note.trim() });
      setNote("");
      await queryClient.invalidateQueries({ queryKey: ["enquiry", id] });
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "The note could not be added");
    } finally {
      setPending(false);
    }
  }

  if (mode === "edit" && existing.isLoading) return <p className="muted">Loading enquiry…</p>;
  if (mode === "edit" && existing.isError) return <p className="form-error">{existing.error.message}</p>;

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <p className="eyebrow">{mode === "new" ? "New file" : "Student file"}</p>
          <h1>{mode === "new" ? "Create an enquiry" : form.student_name || "Enquiry"}</h1>
        </div>
        <Link className="ghost button-link" to="/enquiries">
          Back to the list
        </Link>
      </header>
      <form className="editor" onSubmit={onSubmit}>
        <Field label="Student name" error={errors.student_name}>
          <input value={form.student_name} onChange={(event) => setField("student_name", event.target.value)} />
        </Field>
        <Field label="Email" error={errors.email}>
          <input value={form.email} onChange={(event) => setField("email", event.target.value)} />
        </Field>
        <Field label="Phone" error={errors.phone}>
          <input value={form.phone} onChange={(event) => setField("phone", event.target.value)} />
        </Field>
        <Field label="Nationality" error={errors.nationality}>
          <input value={form.nationality} onChange={(event) => setField("nationality", event.target.value)} />
        </Field>
        <Field label="Course" error={errors.course}>
          <input value={form.course} onChange={(event) => setField("course", event.target.value)} />
        </Field>
        <Field label="Intake" error={errors.intake}>
          <input value={form.intake} onChange={(event) => setField("intake", event.target.value)} />
        </Field>
        <Field label="Status" error="">
          <select value={form.status} onChange={(event) => setField("status", event.target.value)}>
            {STATUSES.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Assigned counsellor" error={errors.assigned_counsellor_id}>
          <select
            value={form.assigned_counsellor_id}
            onChange={(event) => setField("assigned_counsellor_id", event.target.value)}
          >
            <option value="">Choose</option>
            {counsellors.data?.map((counsellor) => (
              <option key={counsellor.id} value={counsellor.id}>
                {counsellor.name}
              </option>
            ))}
          </select>
        </Field>
        {message && <p className={message === "Enquiry saved." ? "saved" : "form-error"}>{message}</p>}
        <button type="submit" disabled={pending}>
          {pending ? "Saving…" : mode === "new" ? "Create enquiry" : "Save changes"}
        </button>
      </form>
      {mode === "edit" && existing.data && (
        <section className="history">
          <article className="panel">
            <h2>Notes</h2>
            <form onSubmit={addNote} className="note-form">
              <textarea value={note} onChange={(event) => setNote(event.target.value)} rows={3} placeholder="Add a note" />
              <button type="submit" disabled={pending || note.trim().length < 2}>
                Add note
              </button>
            </form>
            <ul className="timeline">
              {(existing.data.notes ?? []).map((item) => (
                <li key={`${item.created_at}-${item.text}`}>
                  <strong>{item.author_name}</strong>
                  <small>{formatWhen(item.created_at)}</small>
                  <p>{item.text}</p>
                </li>
              ))}
              {existing.data.notes?.length === 0 && <li className="muted">No notes yet.</li>}
            </ul>
          </article>
          <article className="panel">
            <h2>Status history</h2>
            <ul className="timeline">
              {(existing.data.status_history ?? []).map((event) => (
                <li key={`${event.status}-${event.changed_at}`}>
                  <span className={pillClass(event.status)}>{event.status}</span>
                  <small>{formatWhen(event.changed_at)}</small>
                </li>
              ))}
            </ul>
          </article>
        </section>
      )}
    </div>
  );
}

function Field({ label, error, children }: { label: string; error: string; children: ReactNode }) {
  return (
    <label>
      {label}
      {children}
      {error && <small className="field-error">{error}</small>}
    </label>
  );
}
