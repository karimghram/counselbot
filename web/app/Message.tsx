import type { ChatResponse } from "@/lib/api";

const STATUS_STYLE: Record<ChatResponse["access_status"], string> = {
  ok: "border-neutral-200 bg-white dark:border-neutral-700 dark:bg-neutral-900",
  role_restricted: "border-amber-300 bg-amber-50 dark:border-amber-700 dark:bg-amber-950",
  no_accessible_results: "border-neutral-300 bg-neutral-100 dark:border-neutral-700 dark:bg-neutral-800",
};
const STATUS_LABEL: Record<ChatResponse["access_status"], string> = {
  ok: "",
  role_restricted: "Blocked by role",
  no_accessible_results: "Nothing found",
};
const RETRIEVAL_LABEL = { hybrid_rag: "Hybrid RAG", sql_rag: "SQL RAG" };

export function Message({ question, response }: { question: string; response: ChatResponse }) {
  return (
    <div className="space-y-2">
      <div className="ml-auto w-fit max-w-[85%] rounded-lg bg-blue-600 px-4 py-2 text-white">{question}</div>
      <div className={`max-w-[85%] rounded-lg border px-4 py-3 ${STATUS_STYLE[response.access_status]}`}>
        <div className="mb-2 flex gap-2 text-xs">
          <span className="rounded bg-blue-100 px-2 py-0.5 font-medium text-blue-800 dark:bg-blue-900 dark:text-blue-100">
            {RETRIEVAL_LABEL[response.retrieval_type]}
          </span>
          {STATUS_LABEL[response.access_status] && (
            <span className="rounded bg-neutral-200 px-2 py-0.5 text-neutral-700 dark:bg-neutral-700 dark:text-neutral-100">
              {STATUS_LABEL[response.access_status]}
            </span>
          )}
        </div>
        <p className="whitespace-pre-wrap">{response.answer}</p>
        {response.sources.length > 0 && (
          <ol className="mt-3 space-y-1 border-t border-neutral-200 pt-2 text-sm dark:border-neutral-700">
            {response.sources.map((source, index) => (
              <li key={index}>
                <span className="text-neutral-500">[{index + 1}]</span> {source.source_document}
                <span className="text-neutral-500"> · {source.section_title} · {source.collection}</span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
