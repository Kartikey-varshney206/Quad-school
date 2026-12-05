import { useEffect, useState, type FormEvent } from "react";
import { Trash2, UserPlus } from "lucide-react";
import { api } from "../lib/api";
import type { TrustedContact } from "../types/fraudshield";

export function TrustedCirclePage() {
  const [contacts, setContacts] = useState<TrustedContact[]>([]);
  const [name, setName] = useState("");
  const [method, setMethod] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      const res = await api.listTrustedContacts();
      setContacts(res.contacts);
    } catch {
      setContacts([]);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.addTrustedContact({ contact_name: name, verification_method: method, consent_status: "verified" });
      setName("");
      setMethod("");
      refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add contact");
    }
  }

  async function handleRemove(id: string) {
    await api.deleteTrustedContact(id);
    refresh();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Trusted Circle</h1>
        <p className="mt-1 text-xs text-slate-400">
          Maintain pre-agreed out-of-band verification methods (e.g., family code word or saved callback number) so you
          never rely on voice or video alone.
        </p>
      </div>

      <form onSubmit={handleAdd} className="grid gap-3 rounded-xl border border-slate-800 bg-[#0B1120] p-4 sm:grid-cols-3">
        <input
          type="text"
          required
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Contact Name (e.g., Mom, Branch Manager)"
          className="rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
        />
        <input
          type="text"
          required
          value={method}
          onChange={(e) => setMethod(e.target.value)}
          placeholder="Verification Method (e.g., Saved number + code phrase)"
          className="rounded-lg border border-slate-700 bg-[#060913] px-3 py-2 text-sm text-white"
        />
        <button
          type="submit"
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white"
        >
          <UserPlus className="h-4 w-4" /> Add Contact
        </button>
      </form>
      {error && <p className="text-xs text-rose-300">{error}</p>}

      {contacts.length === 0 ? (
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-8 text-center text-sm text-slate-400">
          No trusted contacts configured yet.
        </div>
      ) : (
        <div className="space-y-2">
          {contacts.map((c) => (
            <div
              key={c.id}
              className="flex items-center justify-between rounded-xl border border-slate-800 bg-[#0B1120] p-4 text-sm"
            >
              <div>
                <div className="font-semibold text-white">{c.contact_name}</div>
                <div className="text-xs text-slate-400">
                  Method: {c.verification_method} • Status: {c.consent_status}
                </div>
              </div>
              <button onClick={() => handleRemove(c.id)} className="text-slate-400 hover:text-rose-400">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
