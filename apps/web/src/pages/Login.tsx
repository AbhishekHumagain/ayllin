import { useState, type FormEvent } from "react";
import { AudioLines, ArrowUpRight, ShieldCheck } from "lucide-react";
import { post } from "../api";
import { Label } from "../components/ui";
export function Login({ onSuccess }: { onSuccess: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await post("/login", { username: "ayllin", password });
      setPassword("");
      onSuccess();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <div className="login-story">
        <div className="brand">
          <span className="brand-mark">
            <AudioLines />
          </span>
          ayllin<span className="brand-dot">.</span>
        </div>
        <Label>YOUR PERSONAL WORKSPACE</Label>
        <h1>
          A little clarity.
          <br />A lot more focus.
        </h1>
        <p>
          Your email, opportunities and deadlines,
          <br />
          brought together in one quiet place.
        </p>
        <div className="privacy-note">
          <ShieldCheck size={19} />
          Your data stays on your Ayllin server.
        </div>
      </div>
      <form className="login-card" onSubmit={submit}>
        <Label>WELCOME BACK</Label>
        <h2>Make room for what matters.</h2>
        <p>Sign in to your personal workspace.</p>
        <label htmlFor="password">Workspace password</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <small>
          Use your existing local dashboard password. Username: ayllin.
        </small>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button className="primary" disabled={busy}>
          {busy ? "Signing in…" : "Enter workspace"}
          <ArrowUpRight size={18} />
        </button>
      </form>
    </main>
  );
}
