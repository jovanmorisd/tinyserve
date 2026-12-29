import { useRef, useState } from "react";

async function* streamAnswer(messages, signal) {
  const r = await fetch("/v1/chat/completions", {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      messages,
      stream: true,
      temperature: 0.7,
      top_p: 0.95,
      chat_template_kwargs: { enable_thinking: false },
    }),
  });
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.error?.message ?? `The server answered ${r.status}`);
  }
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    // A network chunk can end halfway through an event, so keep the unfinished part.
    const events = (buffer + value).split("\n\n");
    buffer = events.pop();
    for (const event of events) {
      const data = event.slice("data: ".length);
      if (data === "[DONE]") return;
      const chunk = JSON.parse(data);
      if (chunk.error) throw new Error(chunk.error.message);
      yield chunk.choices[0]?.delta.content ?? "";
    }
  }
}

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const abort = useRef(null);

  async function send(e) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    const asked = [...messages, { role: "user", content: text }];
    let answer = "";
    setMessages([...asked, { role: "assistant", content: "" }]);
    setDraft("");
    setError("");
    setBusy(true);
    abort.current = new AbortController();
    try {
      for await (const piece of streamAnswer(asked, abort.current.signal)) {
        answer += piece;
        setMessages([...asked, { role: "assistant", content: answer }]);
      }
    } catch (err) {
      if (err.name !== "AbortError") setError(err.message);
    }
    if (!answer) {
      setMessages(messages); // nothing came back: undo the turn and return the text to the box
      setDraft(text);
    }
    setBusy(false);
  }

  return (
    <section className="chat" aria-label="Chat">
      <h2>Try the model</h2>
      <div className="messages" aria-live="polite" aria-busy={busy}>
        {messages.map((m, i) => (
          <p key={i} className={m.role}>
            {m.content || "…"}
          </p>
        ))}
      </div>
      {error && <p role="alert">⚠ {error}</p>}
      <form onSubmit={send}>
        <input
          aria-label="Message"
          placeholder="Ask something"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        {busy ? (
          <button type="button" onClick={() => abort.current.abort()}>
            Stop
          </button>
        ) : (
          <button disabled={!draft.trim()}>Send</button>
        )}
      </form>
    </section>
  );
}
