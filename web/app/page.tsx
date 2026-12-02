"use client";

import { useCallback, useEffect, useState } from "react";
import { Chat } from "./Chat";
import { Login } from "./Login";

// sessionStorage: the token survives a reload but not the closing of the tab.
const TOKEN_KEY = "counselbot-token";

export default function Home() {
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    setToken(sessionStorage.getItem(TOKEN_KEY));
  }, []);

  function onToken(newToken: string) {
    sessionStorage.setItem(TOKEN_KEY, newToken);
    setToken(newToken);
  }

  const onLogout = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken(null);
  }, []);

  return token ? <Chat token={token} onLogout={onLogout} /> : <Login onToken={onToken} />;
}
