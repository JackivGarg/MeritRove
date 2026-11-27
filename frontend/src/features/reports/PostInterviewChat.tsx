import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Send } from "lucide-react";
import { useAuth } from "../../auth/AuthContext";
import { api } from "../../api/client";

interface ChatMessage {
  id: string;
  role: "user" | "coach";
  text: string;
  status?: "thinking" | "error";
}

export function PostInterviewChat({ sessionId }: { sessionId: number }) {
  const { token } = useAuth();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isAsking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  async function ask(event: FormEvent) {
    event.preventDefault();
    if (!token || !question.trim()) return;
    setError("");
    setAsking(true);
    const currentQuestion = question.trim();
    const messageId = `${Date.now()}`;
    const answerId = `${messageId}-answer`;
    setQuestion("");
    setMessages((items) => [
      ...items,
      { id: messageId, role: "user", text: currentQuestion },
      { id: answerId, role: "coach", text: "Thinking through your interview...", status: "thinking" },
    ]);
    try {
      const response = await api.chat(token, sessionId, currentQuestion);
      setMessages((items) =>
        items.map((item) =>
          item.id === answerId ? { ...item, text: response.answer, status: undefined } : item
        )
      );
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : "Could not answer question";
      setError(message);
      setMessages((items) =>
        items.map((item) =>
          item.id === answerId ? { ...item, text: message, status: "error" } : item
        )
      );
    } finally {
      setAsking(false);
    }
  }

  return (
    <section className="chat-panel">
      <div className="panel-header compact">
        <div>
          <p className="eyebrow">Post-interview chat</p>
          <h2>Ask about your performance</h2>
        </div>
        <span className="mode-chip">1 hour TTL</span>
      </div>
      <div className="chat-history">
        {messages.length === 0 ? (
          <p className="muted">Ask what went well, where you lost marks, how to improve a specific answer, or what to practice next.</p>
        ) : messages.map((item) => (
          <article className={`chat-item ${item.role} ${item.status || ""}`} key={item.id}>
            <strong>{item.role === "user" ? "You" : "Coach"}</strong>
            <p>{item.text}</p>
          </article>
        ))}
        <div ref={endRef} />
      </div>
      {error && <div className="form-error">{error}</div>}
      <form className="chat-form" onSubmit={ask}>
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="What was my weakest answer?"
          disabled={isAsking}
        />
        <button className="dark-button" disabled={isAsking || !question.trim()}>
          <Send size={16} /> {isAsking ? "Asking..." : "Ask"}
        </button>
      </form>
    </section>
  );
}
