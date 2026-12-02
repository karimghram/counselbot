"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { askQuestion, ChatResponse, getMe, Me, Unauthorized } from "@/lib/api";
import { Message } from "./Message";

type Exchange = { question: string; response: ChatResponse };

function Badges({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="flex flex-wrap items-center gap-1 text-xs">
      <span className="text-neutral-500">{label}:</span>
      {values.length === 0 && <span className="text-neutral-500">none</span>}
      {values.map((value) => (
        <span key={value} className="rounded-full bg-neutral-200 px-2 py-0.5 dark:bg-neutral-700">
          {value === "*" ? "all matters" : value}
        </span>
      ))}
    </div>
  );
}

export function Chat({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [me, setMe] = useState<Me | null>(null);
  const [history, setHistory] = useState<Exchange[]>([]);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [history, pending]);

  useEffect(() => {
    getMe(token).then(setMe).catch(onLogout);
  }, [token, onLogout]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const asked = question.trim();
    if (!asked) return;
    setPending(true);
    setError(null);
    try {
      const response = await askQuestion(token, asked);
      setHistory((previous) => [...previous, { question: asked, response }]);
      setQuestion("");
    } catch (e) {
      if (e instanceof Unauthorized) onLogout();
      else setError(e instanceof Error ? e.message : "The request failed.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="mx-auto flex h-dvh w-full max-w-3xl flex-col px-4">
      <header className="flex items-start justify-between gap-4 border-b border-neutral-200 py-4 dark:border-neutral-700">
        <div className="space-y-1">
          <div className="font-semibold">
            CounselBot {me && <span className="font-normal text-neutral-500">· {me.display_name} ({me.username})</span>}
          </div>
          {me && (
            <>
              <Badges label="Role" values={[me.role.replaceAll("_", " ")]} />
              <Badges label="Collections" values={me.collections} />
              <Badges label="Matters" values={me.matters} />
            </>
          )}
        </div>
        <button onClick={onLogout} className="text-sm text-blue-600 hover:underline">
          Log out
        </button>
      </header>

      <section className="flex-1 space-y-6 overflow-y-auto py-6">
        {history.length === 0 && <p className="text-sm text-neutral-500">Ask a question about the legal documents or the registers.</p>}
        {history.map((exchange, index) => (
          <Message key={index} {...exchange} />
        ))}
        {pending && <p className="text-sm text-neutral-500">CounselBot is thinking…</p>}
        {error && <p className="text-sm text-red-600">{error}</p>}
        <div ref={bottom} />
      </section>

      <form onSubmit={onSubmit} className="flex gap-2 border-t border-neutral-200 py-4 dark:border-neutral-700">
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="e.g. How many contracts are Under Review?"
          maxLength={2000}
          className="flex-1 rounded-lg border border-neutral-300 bg-transparent px-3 py-2 dark:border-neutral-700"
        />
        <button
          disabled={pending || !question.trim()}
          className="rounded-lg bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </div>
  );
}
