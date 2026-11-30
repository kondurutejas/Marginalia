/** Chat view — ask questions, see streaming answers with citations. */

import { useState, useRef, useEffect, useCallback } from "react";
import { useParams } from "react-router-dom";
import type { Citation, DocumentFile } from "@/types";
import * as api from "@/lib/api";
import "./ChatView.css";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  streaming?: boolean;
}

export default function ChatView() {
  const { chatId: paramChatId } = useParams();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [chatId, setChatId] = useState<string | undefined>(paramChatId);
  const [sending, setSending] = useState(false);
  const [documents, setDocuments] = useState<DocumentFile[]>([]);
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [error, setError] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  // Load existing chat if chatId is provided
  useEffect(() => {
    if (paramChatId) {
      api.getChat(paramChatId).then((chat) => {
        setChatId(chat.id);
        setMessages(
          chat.messages.map((m) => ({
            id: m.id,
            role: m.role as "user" | "assistant",
            content: m.content,
            citations: m.citations || undefined,
          }))
        );
      }).catch(() => setError("Could not load this conversation."));
    }
  }, [paramChatId]);

  // Load documents for the filter
  useEffect(() => {
    api.listDocuments().then(({ documents: docs }) => {
      setDocuments(docs.filter((d) => d.status === "completed"));
    }).catch(() => {});
  }, []);

  // Scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(async () => {
    const q = input.trim();
    if (!q || sending) return;

    setInput("");
    setError("");
    setSending(true);

    // Add user message
    const userMsg: Message = { id: `u-${Date.now()}`, role: "user", content: q };
    const assistantMsg: Message = { id: `a-${Date.now()}`, role: "assistant", content: "", streaming: true };
    setMessages((prev) => [...prev, userMsg, assistantMsg]);

    try {
      await api.sendChatMessage(
        q,
        {
          onCitations: (citations) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, citations } : m
              )
            );
          },
          onToken: (text) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, content: m.content + text } : m
              )
            );
          },
          onDone: (data) => {
            setChatId(data.chat_id);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id ? { ...m, streaming: false } : m
              )
            );
          },
          onError: (errMsg) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsg.id
                  ? { ...m, content: errMsg, streaming: false }
                  : m
              )
            );
          },
        },
        chatId,
        selectedDocs.length > 0 ? selectedDocs : undefined,
      );
    } catch (err: any) {
      setError(err.message || "Failed to send message");
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }, [input, sending, chatId, selectedDocs]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const toggleDoc = (id: string) => {
    setSelectedDocs((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  };

  return (
    <div className="chat-page">
      <div className="chat-container">
        {/* Messages */}
        <div className="chat-messages" role="log" aria-label="Conversation">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <h3>Ask a question about your documents</h3>
              <p>Upload PDFs in the Documents tab, then ask anything here. Answers will cite the specific page and file.</p>
            </div>
          ) : (
            messages.map((msg) => (
              <div key={msg.id} className={`chat-msg chat-msg-${msg.role}`}>
                <div className="chat-msg-label">
                  {msg.role === "user" ? "You" : "Marginalia"}
                </div>
                <div className="chat-msg-content">
                  {msg.content || (msg.streaming && <span className="chat-typing" aria-label="Generating answer">···</span>)}
                </div>
                {msg.citations && msg.citations.length > 0 && (
                  <div className="chat-citations" aria-label="Sources">
                    <span className="citations-label">Sources:</span>
                    {msg.citations.map((c, i) => (
                      <span key={i} className="citation-tag badge badge-neutral" title={c.snippet}>
                        {c.filename}, p.{c.page}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div className="chat-input-area">
          {/* Document filter */}
          {documents.length > 0 && (
            <div className="chat-doc-filter">
              <span className="filter-label">Filter by document:</span>
              <div className="filter-tags">
                {documents.map((doc) => (
                  <button
                    key={doc.id}
                    className={`btn btn-sm ${selectedDocs.includes(doc.id) ? "btn-primary" : "btn-secondary"}`}
                    onClick={() => toggleDoc(doc.id)}
                    aria-pressed={selectedDocs.includes(doc.id)}
                  >
                    {doc.original_filename}
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && <div className="chat-error" role="alert">{error}</div>}

          <div className="chat-input-row">
            <textarea
              ref={inputRef}
              className="chat-input input-field"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question about your documents..."
              rows={1}
              disabled={sending}
              aria-label="Question input"
            />
            <button
              className="btn btn-primary chat-send"
              onClick={handleSend}
              disabled={sending || !input.trim()}
              aria-label="Send question"
            >
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
                <path d="M16 2L8.5 9.5M16 2l-5 14-2.5-6.5L2 7l14-5z" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
