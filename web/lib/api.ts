// Every call except /login sends the token. The server reads the role and the
// matters from it, so nothing this file sends can change what the user may see.

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Me = {
  username: string;
  display_name: string;
  role: string;
  collections: string[];
  matters: string[];
};

export type Source = { source_document: string; section_title: string; collection: string };

export type ChatResponse = {
  answer: string;
  sources: Source[];
  retrieval_type: "hybrid_rag" | "sql_rag";
  role: string;
  access_status: "ok" | "role_restricted" | "no_accessible_results";
};

export class Unauthorized extends Error {}

async function call<T>(path: string, init: RequestInit, token?: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (response.status === 401) {
    const body = await response.json().catch(() => ({}));
    throw new Unauthorized(body.detail ?? "Please log in again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `The server answered ${response.status}.`);
  }
  return response.json();
}

export async function login(username: string, password: string): Promise<string> {
  const body = await call<{ access_token: string }>("/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  return body.access_token;
}

export const getMe = (token: string) => call<Me>("/me", { method: "GET" }, token);

export const askQuestion = (token: string, question: string) =>
  call<ChatResponse>("/chat", { method: "POST", body: JSON.stringify({ question }) }, token);
