import { useState } from "react";
import type { FormEvent } from "react";
import { X } from "lucide-react";
import { useAuth } from "../auth/AuthContext";

interface AuthDialogProps {
  mode: "login" | "signup";
  onClose: () => void;
}

export function AuthDialog({ mode: initialMode, onClose }: AuthDialogProps) {
  const auth = useAuth();
  const [mode, setMode] = useState(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await auth.login(email, password);
      } else {
        await auth.signup(name, email, password, phone);
      }
      onClose();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" role="presentation">
      <section className="auth-dialog" role="dialog" aria-modal="true" aria-label={mode === "login" ? "Login" : "Sign up"}>
        <button className="modal-close" onClick={onClose} aria-label="Close"><X size={18} /></button>
        <p className="eyebrow">Candidate access</p>
        <h2>{mode === "login" ? "Welcome back" : "Create your interview profile"}</h2>
        <p className="muted">
          {mode === "login"
            ? "Continue your practice sessions, reports, and interview memory."
            : "Start with a candidate account. Your interview history and insights stay linked to this profile."}
        </p>
        <form onSubmit={submit} className="auth-form">
          {mode === "signup" && (
            <label>
              Full name
              <input value={name} onChange={(event) => setName(event.target.value)} required placeholder="Your name" />
            </label>
          )}
          <label>
            Username or email
            <input value={email} onChange={(event) => setEmail(event.target.value)} required placeholder="you@example.com" />
          </label>
          {mode === "signup" && (
            <label>
              Phone
              <input value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="Optional" />
            </label>
          )}
          <label>
            Password
            <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required placeholder="Password" />
          </label>
          {error && <div className="form-error">{error}</div>}
          <button className="dark-button wide" disabled={isSubmitting}>{isSubmitting ? "Please wait..." : mode === "login" ? "Login" : "Sign up"}</button>
        </form>
        <button className="link-button" onClick={() => setMode(mode === "login" ? "signup" : "login")}>
          {mode === "login" ? "Need an account? Sign up" : "Already have an account? Login"}
        </button>
      </section>
    </div>
  );
}
