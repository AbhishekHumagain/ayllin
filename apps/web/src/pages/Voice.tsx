import { useState, useRef, useEffect } from "react";
import { AudioLines, ArrowUpRight, Mic } from "lucide-react";
import { api, post, safeLink, ApiError } from "../api";
import { Label } from "../components/ui";
import { NetryxaDownload } from "../components/NetryxaDownload";

type Thread = { id: string; title: string };
type Source = { id: string; title: string; provider: string; url?: string };
type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[];
};
type Memory = { id: string; content: string };

export function Voice() {
  const [query, setQuery] = useState("");
  const [projectPrompt, setProjectPrompt] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [audio, setAudio] = useState(false);
  const [revision, setRevision] = useState(0);
  const [voice, setVoice] = useState<{ ready: boolean } | null>(null);
  const [model, setModel] = useState<{
    ready: boolean;
    model: string;
    message: string;
  } | null>(null);
  const [threads, setThreads] = useState<Thread[]>([]);
  const [selected, setSelected] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [memories, setMemories] = useState<Memory[]>([]);
  const [preference, setPreference] = useState("");
  const player = useRef<HTMLAudioElement | null>(null);
  const objectUrl = useRef<string | null>(null);
  const epoch = useRef(0);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    const controller = new AbortController();
    const options = { signal: controller.signal };
    setLoading(true);
    Promise.all([
      api<{ ready: boolean }>("/voice/status", options).catch(() => ({
        ready: false,
      })),
      api<{ ready: boolean; model: string; message: string }>(
        "/chat/status",
        options,
      ),
      api<{ conversations: Thread[] }>("/conversations", options),
      api<{ memories: Memory[] }>("/memories", options),
    ])
      .then(async ([speech, engine, saved, notes]) => {
        if (controller.signal.aborted) return;
        setVoice(speech);
        setModel(engine);
        setThreads(saved.conversations);
        setMemories(notes.memories);
        if (saved.conversations.length) {
          const first = saved.conversations[0].id;
          const history = await api<{ messages: Message[] }>(
            `/conversations/${first}`,
            options,
          );
          if (controller.signal.aborted) return;
          setSelected(first);
          setMessages(history.messages);
        } else {
          setSelected("");
          setMessages([]);
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          setError(
            e instanceof ApiError && e.status === 404
              ? "Deploy the updated Ayllin backend and configure Ollama to enable conversations. Your account dashboard remains available."
              : (e as Error).message,
          );
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => {
      mounted.current = false;
      epoch.current++;
      controller.abort();
      player.current?.pause();
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    };
  }, [revision]);

  async function play(text: string) {
    const response = await fetch("/api/voice/speech", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text.slice(0, 1500) }),
    });
    if (!response.ok)
      throw new Error(
        "Your reply is saved. Server voice is unavailable; try again without speech.",
      );
    const blob = await response.blob();
    if (!mounted.current) return;
    if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    objectUrl.current = URL.createObjectURL(blob);
    player.current = new Audio(objectUrl.current);
    await player.current.play();
  }

  async function ask(text: string) {
    if (busy) return;
    if (
      /\bnetryxa\b/i.test(text) &&
      !/\b(send|submit|delete|cancel|apply|upload|purchase|approve)\b/i.test(
        text,
      )
    ) {
      setProjectPrompt(true);
      setError("");
      setQuery("");
      return;
    }
    if (loading || !text.trim() || !model?.ready) return;
    setProjectPrompt(false);
    setBusy(true);
    setError("");
    player.current?.pause();
    const request = ++epoch.current;
    try {
      let id = selected;
      if (!id) {
        const thread = await post<Thread>("/conversations");
        id = thread.id;
        if (!mounted.current || request !== epoch.current) return;
        setSelected(id);
        setThreads((all) => [thread, ...all]);
      }
      const result = await post<{ messages: Message[] }>(
        `/conversations/${id}/messages`,
        { content: text },
      );
      if (!mounted.current || request !== epoch.current) return;
      setMessages((all) => [...all, ...result.messages]);
      setQuery("");
      setThreads((all) =>
        all.map((t) =>
          t.id === id && t.title === "New conversation"
            ? { ...t, title: text.slice(0, 70) }
            : t,
        ),
      );
      if (audio)
        await play(result.messages[result.messages.length - 1].content);
    } catch (e) {
      if (mounted.current && request === epoch.current)
        setError((e as Error).message);
    } finally {
      if (mounted.current && request === epoch.current) setBusy(false);
    }
  }

  async function select(id: string) {
    player.current?.pause();
    if (!id) {
      setSelected("");
      setMessages([]);
      return;
    }
    setBusy(true);
    setError("");
    player.current?.pause();
    const request = ++epoch.current;
    try {
      const result = await api<{ messages: Message[] }>(`/conversations/${id}`);
      if (mounted.current && request === epoch.current) {
        setSelected(id);
        setMessages(result.messages);
      }
    } catch (e) {
      if (mounted.current) setError((e as Error).message);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  async function removeConversation() {
    setBusy(true);
    setError("");
    player.current?.pause();
    try {
      await api(`/conversations/${selected}`, { method: "DELETE" });
      if (!mounted.current) return;
      setThreads((all) => all.filter((t) => t.id !== selected));
      setSelected("");
      setMessages([]);
    } catch (e) {
      if (mounted.current) setError((e as Error).message);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  async function savePreference() {
    setBusy(true);
    setError("");
    try {
      const note = await post<Memory>("/memories", { content: preference });
      if (mounted.current) {
        setMemories((all) => [...all, note]);
        setPreference("");
      }
    } catch (e) {
      if (mounted.current) setError((e as Error).message);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  async function forget(id: string) {
    setBusy(true);
    setError("");
    try {
      await api(`/memories/${id}`, { method: "DELETE" });
      if (mounted.current) setMemories((all) => all.filter((m) => m.id !== id));
    } catch (e) {
      if (mounted.current) setError((e as Error).message);
    } finally {
      if (mounted.current) setBusy(false);
    }
  }

  return (
    <>
      <section className="hero">
        <div>
          <Label>A MOMENT OF CLARITY</Label>
          <h1>
            Ask. Listen. Get going<span>.</span>
          </h1>
          <p>
            Your conversation, connected information, and preferences in one
            place.
          </p>
        </div>
      </section>
      <section className="panel voice-panel">
        <div className="voice-orb">
          <AudioLines size={45} />
        </div>
        <h2>Let’s talk.</h2>
        <p role="status">
          {loading
            ? "Loading your conversations…"
            : model
              ? `${model.model}: ${model.message}`
              : "Conversation service is unavailable."}
        </p>
        <div className="chat-controls">
          <label htmlFor="conversation">Saved conversation</label>
          <select
            id="conversation"
            value={selected}
            disabled={busy || loading}
            onChange={(e) => void select(e.target.value)}
          >
            <option value="">New conversation</option>
            {threads.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            className="secondary"
            disabled={busy || loading}
            onClick={() => void select("")}
          >
            New conversation
          </button>
          <button
            type="button"
            className="text-button"
            disabled={busy || loading || !selected}
            onClick={() => void removeConversation()}
          >
            Delete conversation
          </button>
        </div>
        <div className="chat-transcript" role="log" aria-label="Conversation">
          {messages.map((message) => (
            <article
              className={`chat-message ${message.role}`}
              key={message.id}
            >
              <Label>{message.role === "user" ? "YOU" : "AYLLIN"}</Label>
              <p>{message.content}</p>
              {message.sources?.length > 0 && (
                <ul className="chat-sources" aria-label="Answer sources">
                  {message.sources.map((source) => (
                    <li key={source.id}>
                      {safeLink(source.url) ? (
                        <a
                          href={safeLink(source.url)}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {source.title}
                        </a>
                      ) : (
                        source.title
                      )}
                      <small> · {source.provider}</small>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))}
        </div>
        <div className="prompt-chips">
          <button
            type="button"
            disabled={busy}
            onClick={() => void ask("Download Netryxa")}
          >
            Download Netryxa
          </button>
          {[
            "What should I focus on today?",
            "Which job fits my profile best, and why?",
            "What deadlines are coming up?",
          ].map((prompt) => (
            <button
              disabled={busy || loading || !model?.ready}
              key={prompt}
              onClick={() => {
                setQuery(prompt);
                void ask(prompt);
              }}
            >
              {prompt}
              <ArrowUpRight size={14} />
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void ask(query);
          }}
        >
          <label className="sr-only" htmlFor="question">
            Ask Ayllin
          </label>
          <div className="question-input">
            <input
              id="question"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask a question, then follow up…"
              maxLength={2000}
              required
              disabled={busy || loading}
            />
            <button
              className="primary"
              disabled={busy || loading || !model?.ready}
            >
              {busy ? "Thinking…" : "Ask"}
              <ArrowUpRight size={17} />
            </button>
          </div>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={audio}
              disabled={!voice?.ready || busy}
              onChange={(e) => setAudio(e.target.checked)}
            />
            Read replies aloud with the English male voice
          </label>
        </form>
        <p className="fine-print">
          {voice?.ready
            ? "English male server voice is ready."
            : "Voice is not set up on this server yet. Text replies are available."}{" "}
          <button
            className="text-button"
            type="button"
            disabled={busy || loading}
            onClick={() => {
              setError("");
              setRevision((n) => n + 1);
            }}
          >
            Refresh voice status
          </button>
        </p>
        {projectPrompt && (
          <section className="voice-answer">
            <p>What would you like to name your project?</p>
            <NetryxaDownload />
          </section>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <p className="fine-print">
          <Mic size={14} />
          Answers use saved, bounded snapshots of your connected data. No
          account actions are performed. Conversations stay on your Ayllin
          server until deleted.
        </p>
      </section>
      <section className="panel memory-notes">
        <h2>What Ayllin remembers</h2>
        <p>
          Save preferences you want used across conversations and devices. Only
          preferences you explicitly add here are saved as long-term memory.
        </p>
        <ul>
          {memories.map((memory) => (
            <li key={memory.id}>
              <span>{memory.content}</span>
              <button
                type="button"
                className="text-button"
                disabled={busy || loading}
                onClick={() => void forget(memory.id)}
              >
                Forget preference
              </button>
            </li>
          ))}
        </ul>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void savePreference();
          }}
        >
          <label htmlFor="preference">Remember a preference</label>
          <input
            id="preference"
            maxLength={300}
            required
            value={preference}
            onChange={(e) => setPreference(e.target.value)}
            placeholder="For example: I prefer remote Python backend roles."
          />
          <button
            className="secondary"
            disabled={busy || loading || !model || memories.length >= 20}
          >
            Remember
          </button>
        </form>
      </section>
    </>
  );
}
