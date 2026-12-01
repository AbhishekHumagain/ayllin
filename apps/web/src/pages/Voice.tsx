import { useState, useRef, useEffect } from "react";
import { AudioLines, ArrowUpRight, Mic } from "lucide-react";
import { post } from "../api";
import { Label } from "../components/ui";
export function Voice() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [audio, setAudio] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);
  const objectUrl = useRef<string | null>(null);
  useEffect(
    () => () => {
      player.current?.pause();
      if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
    },
    [],
  );
  async function ask(text: string) {
    setBusy(true);
    setError("");
    setAnswer("");
    player.current?.pause();
    try {
      const result = await post<{ answer: string }>("/voice/query", {
        query: text,
        language: "en-US",
      });
      setAnswer(result.answer);
      if (audio) {
        const response = await fetch("/api/voice/speech", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: result.answer.slice(0, 1500) }),
        });
        if (!response.ok)
          throw new Error(
            "Text reply is ready. Local voice is unavailable; check the server voice setup.",
          );
        if (objectUrl.current) URL.revokeObjectURL(objectUrl.current);
        objectUrl.current = URL.createObjectURL(await response.blob());
        player.current = new Audio(objectUrl.current);
        await player.current.play();
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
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
          <p>Your connected information, in plain English.</p>
        </div>
      </section>
      <section className="panel voice-panel">
        <div className="voice-orb">
          <AudioLines size={45} />
        </div>
        <h2>What’s on your mind?</h2>
        <p>Ask about your priorities, job matches, project or alerts.</p>
        <div className="prompt-chips">
          {[
            "What are my priorities?",
            "Any job emails?",
            "Project progress",
            "Notification status",
          ].map((prompt) => (
            <button
              disabled={busy}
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
              placeholder="Ask Ayllin a question…"
              maxLength={300}
              required
            />
            <button className="primary" disabled={busy}>
              {busy ? "Thinking…" : "Ask"}
              <ArrowUpRight size={17} />
            </button>
          </div>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={audio}
              onChange={(e) => setAudio(e.target.checked)}
            />
            Read replies aloud with the local male voice
          </label>
        </form>
        {answer && (
          <div className="voice-answer" role="status">
            <Label>AYLLIN</Label>
            <p>{answer}</p>
          </div>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <p className="fine-print">
          <Mic size={14} /> Push-to-talk is available in the Android app. Custom
          “Hey Ayllin” wake-word activation is not implemented. This interface
          reads status only.
        </p>
      </section>
    </>
  );
}
