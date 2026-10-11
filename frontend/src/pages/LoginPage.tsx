import { useState, type FormEvent } from "react";
import { useToast } from "../components/feedback";
import { Spinner } from "../components/ui";
import { api } from "../lib/api";

export default function LoginPage({ onLogin }: { onLogin: () => void }) {
  const [password, setPassword] = useState("");
  const [username, setUsername] = useState("admin");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/auth/login", { username, password });
      toast("Welkom terug");
      onLogin();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const today = new Date();
  const month = today.toLocaleDateString("nl-BE", { month: "long" });

  return (
    <div className="flex min-h-dvh items-center justify-center px-5 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-10 text-center">
          <p className="eyebrow">INK Calendar</p>
          <p className="mt-4 font-serif text-[7rem] font-normal leading-[.8] tracking-tight">{today.getDate()}</p>
          <p className="mt-3 font-serif text-2xl italic text-ink-soft">{month}</p>
        </div>
        <form onSubmit={submit} className="card space-y-4 p-6">
          <div className="space-y-1.5">
            <label htmlFor="u" className="block text-sm font-medium">Gebruikersnaam</label>
            <input id="u" className="input" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="p" className="block text-sm font-medium">Wachtwoord</label>
            <input
              id="p"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              autoFocus
            />
          </div>
          {error && <p className="text-sm text-accent" role="alert">{error}</p>}
          <button className="btn-primary w-full" disabled={busy || !password}>
            {busy && <Spinner />} Aanmelden
          </button>
        </form>
        <p className="mt-6 text-center text-[13px] text-ink-faint">
          Wachtwoord vergeten? Zie de README voor het herstellen van de toegang.
        </p>
      </div>
    </div>
  );
}
