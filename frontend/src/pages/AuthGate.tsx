import { useState, type FormEvent } from "react";
import type { Session } from "@supabase/supabase-js";
import { Lock, Shield } from "lucide-react";
import { isSupabaseConfigured, supabase } from "../lib/supabase";

export function AuthGate({ onAuthenticated }: { onAuthenticated?: (session: Session) => void }) {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!isSupabaseConfigured || !supabase) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#060913] p-6">
        <div className="max-w-lg rounded-2xl border border-indigo-500/30 bg-[#0B1120] p-8 shadow-2xl">
          <div className="flex items-center gap-3">
            <Shield className="h-8 w-8 text-blue-400" />
            <h1 className="text-xl font-bold text-white">FraudShield AI — Auth Configuration Needed</h1>
          </div>
          <p className="mt-4 text-sm text-slate-300">
            Authentication is enforced via Supabase Auth and Row Level Security. Add your Supabase URL and public
            anon key to <code className="rounded bg-slate-800 px-1.5 py-0.5 text-blue-300">frontend/.env</code> and{" "}
            <code className="rounded bg-slate-800 px-1.5 py-0.5 text-blue-300">.env</code> to sign in:
          </p>
          <pre className="mt-4 overflow-x-auto rounded-lg border border-slate-800 bg-[#060913] p-3 text-xs text-slate-300">
{`VITE_API_BASE_URL=http://localhost:8000
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-public-anon-key`}
          </pre>
        </div>
      </div>
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!supabase) return;
    setLoading(true);
    setError(null);
    setMessage(null);
    try {
      if (mode === "signin") {
        const { data, error: err } = await supabase.auth.signInWithPassword({ email, password });
        if (err) throw err;
        if (data.session) onAuthenticated?.(data.session);
      } else {
        const { data, error: err } = await supabase.auth.signUp({ email, password });
        if (err) throw err;
        if (data.session) {
          onAuthenticated?.(data.session);
          return;
        }
        setMode("signin");
        setMessage(
          "Account created! Confirm your email from your inbox (or turn off 'Confirm email' in Supabase Auth Providers -> Email), then Sign In to open the Dashboard."
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#060913] p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-[#0B1120] p-7 shadow-2xl">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 to-purple-600">
            <Lock className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white">FraudShield AI</h1>
            <p className="text-xs text-slate-400">Protected by Supabase Auth & RLS</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300">Password</label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
            />
          </div>

          {error && <p className="rounded-lg bg-rose-500/15 p-2.5 text-xs text-rose-300">{error}</p>}
          {message && <p className="rounded-lg bg-emerald-500/15 p-2.5 text-xs text-emerald-300">{message}</p>}

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-gradient-to-r from-blue-600 to-purple-600 py-2.5 text-sm font-semibold text-white hover:opacity-95 disabled:opacity-50"
          >
            {loading ? "Authenticating..." : mode === "signin" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <button
          type="button"
          onClick={() => setMode(mode === "signin" ? "signup" : "signin")}
          className="mt-4 w-full text-center text-xs text-indigo-300 hover:underline"
        >
          {mode === "signin" ? "Need an account? Sign up" : "Already have an account? Sign in"}
        </button>
      </div>
    </div>
  );
}
