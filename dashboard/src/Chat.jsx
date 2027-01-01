import { useEffect, useRef, useState } from "react";
import { API } from "./api.js";

// Without this, the model refuses many harmless questions when thinking is off.
const SYSTEM = {
  role: "system",
  content: "You are a helpful assistant. Answer the question directly and briefly.",
};

async function* streamAnswer(messages, signal) {
  const r = await fetch(`${API}/v1/chat/completions`, {
    method: "POST",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      messages: [SYSTEM, ...messages],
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

const STATUS = {
  connecting: "The real model is waking up. This can take about a minute. Try the board while you wait.",
  offline: "The model is not running at the moment. The board shows a simulation until it is back.",
  paused: "The real model is asleep to save money. Move or tap anywhere to wake it.",
};

const EXAMPLES = ["Why is the sky blue?", "What is a GPU?", "Name three uses of Python."];

export default function Chat({ status, online, onSend }) {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const abort = useRef(null);
  const list = useRef(null);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [messages]);

  async function send(text) {
    if (!text || busy) return;
    const asked = [...messages, { role: "user", content: text }];
    let answer = "";
    setMessages([...asked, { role: "assistant", content: "" }]);
    setDraft("");
    setError("");
    setBusy(true);
    onSend();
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

  if (!online) return <p className="asleep">{STATUS[status]}</p>;
  return (
    <div className="chat">
      {messages.length === 0 && (
        <div className="examples">
          <p>Not sure what to ask? Try one of these.</p>
          {EXAMPLES.map((text) => (
            <button key={text} onClick={() => send(text)}>
              {text}
            </button>
          ))}
        </div>
      )}
      <div className="messages" aria-live="polite" aria-busy={busy} ref={list} tabIndex={messages.length ? 0 : -1}>
        {messages.map((m, i) => (
          <p key={i} className={m.role}>
            {m.content || "Thinking"}
          </p>
        ))}
      </div>
      {error && <p role="alert">{error}</p>}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(draft.trim());
        }}
      >
        <input
          aria-label="Your question"
          placeholder="Ask the model something"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        {busy ? (
          <button type="button" className="main" onClick={() => abort.current.abort()}>
            Stop
          </button>
        ) : (
          <button className="main" disabled={!draft.trim()}>
            Ask
          </button>
        )}
      </form>
      {status !== "live" && <p className="asleep">{STATUS[status]}</p>}
    </div>
  );
}
