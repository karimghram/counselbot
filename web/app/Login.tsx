"use client";

import { useState } from "react";
import { login } from "@/lib/api";

// The demo accounts of the assignment. Same-role pairs (adv.rao and adv.nair,
// adv.khan and adv.iyer, comp.deshpande and comp.bose) show the matter wall.
const DEMO_USERS = [
  { username: "gc.sharma", role: "general_counsel", matters: "all" },
  { username: "adv.rao", role: "corporate_counsel", matters: "MTR-017" },
  { username: "adv.nair", role: "corporate_counsel", matters: "MTR-031" },
  { username: "adv.khan", role: "litigation_counsel", matters: "MTR-031, MTR-044" },
  { username: "adv.iyer", role: "litigation_counsel", matters: "MTR-044" },
  { username: "comp.deshpande", role: "compliance_officer", matters: "MTR-023" },
  { username: "comp.bose", role: "compliance_officer", matters: "none" },
  { username: "para.sneha", role: "paralegal", matters: "MTR-017" },
];
const DEMO_PASSWORD = "demo@123";

export function Login({ onToken }: { onToken: (token: string) => void }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);

  async function onPick(username: string) {
    setPending(username);
    setError(null);
    try {
      onToken(await login(username, DEMO_PASSWORD));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Login failed.");
    } finally {
      setPending(null);
    }
  }

  return (
    <main className="mx-auto w-full max-w-2xl px-4 py-12">
      <h1 className="text-3xl font-semibold">CounselBot</h1>
      <p className="mt-1 text-sm text-neutral-500">Veridian Legal Hub. Choose a demo account (password demo@123).</p>
      <ul className="mt-8 grid gap-3 sm:grid-cols-2">
        {DEMO_USERS.map((user) => (
          <li key={user.username}>
            <button
              onClick={() => onPick(user.username)}
              disabled={pending !== null}
              className="w-full rounded-lg border border-neutral-300 p-4 text-left hover:border-blue-500 hover:bg-blue-50 disabled:opacity-50 dark:border-neutral-700 dark:hover:bg-blue-950"
            >
              <div className="font-medium">{pending === user.username ? "Signing in…" : user.username}</div>
              <div className="text-sm text-neutral-500">{user.role.replaceAll("_", " ")}</div>
              <div className="text-xs text-neutral-500">Matters: {user.matters}</div>
            </button>
          </li>
        ))}
      </ul>
      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
    </main>
  );
}
