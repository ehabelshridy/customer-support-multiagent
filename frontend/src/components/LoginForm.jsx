import { useState } from "react";
import { api } from "../api.js";

const DEMO_ACCOUNTS = [
  { username: "amina", label: "Customer: Amina" },
  { username: "omar", label: "Customer: Omar" },
  { username: "operator", label: "Operator" },
];
const DEMO_PASSWORD = "demo1234";

export default function LoginForm({ onLogin }) {
  const [username, setUsername] = useState("amina");
  const [password, setPassword] = useState(DEMO_PASSWORD);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await api.login(username, password));
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <form className="ticket-form login-card" onSubmit={handleSubmit}>
        <h2>Support Desk</h2>
        {error && <div className="error-banner">{error}</div>}
        <div>
          <label className="field-label" htmlFor="username">Username</label>
          <input id="username" className="field-input" value={username}
            onChange={(e) => setUsername(e.target.value)} />
        </div>
        <div>
          <label className="field-label" htmlFor="password">Password</label>
          <input id="password" type="password" className="field-input" value={password}
            onChange={(e) => setPassword(e.target.value)} />
        </div>
        <div className="presets">
          {DEMO_ACCOUNTS.map((a) => (
            <button key={a.username} type="button" className="preset-chip"
              onClick={() => { setUsername(a.username); setPassword(DEMO_PASSWORD); }}>
              {a.label}
            </button>
          ))}
        </div>
        <button className="btn-primary" type="submit" disabled={busy}>
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}
