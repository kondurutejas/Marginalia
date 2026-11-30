/** Chat history page. */

import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import type { Chat } from "@/types";
import * as api from "@/lib/api";
import "./ChatHistory.css";

export default function ChatHistory() {
  const [chats, setChats] = useState<Chat[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .listChats()
      .then(({ chats: c }) => setChats(c))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) +
      " at " +
      d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  };

  return (
    <div className="page-container">
      <header className="history-header">
        <h2>Conversation history</h2>
      </header>

      {loading ? (
        <div className="history-skeleton" aria-busy="true">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="card skeleton" style={{ height: 64 }} />
          ))}
        </div>
      ) : error ? (
        <div className="docs-error" role="alert">
          {error}
        </div>
      ) : chats.length === 0 ? (
        <div className="docs-empty">
          <p>No conversations yet.</p>
          <p className="docs-empty-hint">
            Go to <Link to="/app/chat">Ask a question</Link> to start your first conversation.
          </p>
        </div>
      ) : (
        <ul className="history-list" aria-label="Past conversations">
          {chats.map((chat) => (
            <li key={chat.id}>
              <Link to={`/app/chat/${chat.id}`} className="history-item card">
                <span className="history-title">{chat.title}</span>
                <span className="history-meta">{formatDate(chat.updated_at)}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
