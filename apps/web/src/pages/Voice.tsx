import { useState, useRef, useEffect } from "react";
import { AudioLines, ArrowUpRight, Mic } from "lucide-react";
import { api, post } from "../api";
import { Label } from "../components/ui";
import { NetryxaDownload } from "../components/NetryxaDownload";
export function Voice() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [projectPrompt, setProjectPrompt] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [audio, setAudio] = useState(false);
  const [voiceRevision, setVoiceRevision] = useState(0);
  const [voice, setVoice] = useState<{ ready: boolean; name: string } | null>(
    null,
  );
  useEffect(() => {
    const controller = new AbortController();
    api<{ ready: boolean; name: string }>("/voice/status", {
      signal: controller.signal,
    })
      .then(setVoice)
      .catch((e) => {
        if (e.name !== "AbortError")
          setVoice({ ready: false, name: "Server voice" });
      });
    return () => controller.abort();
  }, [voiceRevision]);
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
    setProjectPrompt(false);
    player.current?.pause();
    try {
      const result = await post<{ answer: string; action?: string }>(
        "/voice/query",
        {
          query: text,
          language: "en-US",
        },
      );
      setAnswer(result.answer);
      setProjectPrompt(result.action === "netryxa_project");
      if (audio) {
        const response = await fetch("/api/voice/speech", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: result.answer.slice(0, 1500) }),
        });
        if (!response.ok) {
          const failure = await response.json().catch(() => ({}));
          throw new Error(
            typeof failure.detail === "string"
              ? failure.detail
              : "Text reply is ready. Server voice is currently unavailable.",
          );
        }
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
            "Download Netryxa",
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
              disabled={!voice?.ready || busy}
              onChange={(e) => setAudio(e.target.checked)}
            />
            Read replies aloud with the English male voice
          </label>
        </form>
        <p className="fine-print" role="status">
          {voice === null
            ? "Checking server voice…"
            : voice.ready
              ? "English male server voice is ready."
              : "Voice is not set up on this server yet. Text replies are available."}{" "}
          <button
            className="text-button"
            type="button"
            onClick={() => setVoiceRevision((n) => n + 1)}
          >
            Refresh voice status
          </button>
        </p>
        {answer && (
          <div className="voice-answer" role="status">
            <Label>AYLLIN</Label>
            <p>{answer}</p>
            {projectPrompt && <NetryxaDownload />}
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
          reads status; project downloads require the name form and your click.
        </p>
      </section>
    </>
  );
}
