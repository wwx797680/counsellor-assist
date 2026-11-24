import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";
import { login } from "../api";
import { useAuth } from "../session";

export function LoginPage() {
  const { session, setSession } = useAuth();
  const [email, setEmail] = useState("sara.rahman@example.com");
  const [password, setPassword] = useState("Counsellor123!");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  if (session) return <Navigate to="/dashboard" replace />;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      setSession(await login(email, password));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="login-screen">
      <form className="login-card" onSubmit={onSubmit}>
        <p className="eyebrow">Internal desk</p>
        <h1>Counsellor Assist</h1>
        <p className="lede">
          Answers from the uploaded handbooks, and a record of every student enquiry until it is closed.
        </p>
        <label>
          Email
          <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" required />
        </label>
        <label>
          Password
          <input value={password} onChange={(event) => setPassword(event.target.value)} type="password" required />
        </label>
        {error && <p className="form-error">{error}</p>}
        <button type="submit" disabled={pending}>
          {pending ? "Signing in…" : "Sign in"}
        </button>
        <div className="demo-accounts">
          <span>Admin · admin@example.com · Admin123!</span>
          <span>Counsellor · sara.rahman@example.com · Counsellor123!</span>
        </div>
      </form>
    </div>
  );
}
