import { useEffect, useState } from "react";
import { API } from "./api.js";
import Benchmarks from "./Benchmarks.jsx";
import Board from "./Board.jsx";
import Chat from "./Chat.jsx";
import LineChart from "./LineChart.jsx";

const HISTORY = 120; // one sample a second, so two minutes
const IDLE_LIMIT = 5 * 60 * 1000;
const RETRY = 10; // seconds between tries while no server answers

const count = (v) => v.toLocaleString(undefined, { maximumFractionDigits: 0 });
const rate = (v) => v.toLocaleString(undefined, { maximumFractionDigits: 1 });
const seconds = (v) => (v < 1 ? `${Math.round(v * 1000)} ms` : `${v.toFixed(1)} s`);
const gigabytes = (v) => `${(v / 1e9).toFixed(1)} GB`;

const CHARTS = [
  { title: "Tokens per second", series: { tokens_per_second: "Tokens/s" }, format: count },
  { title: "Requests per second", series: { requests_per_second: "Requests/s" }, format: rate },
  { title: "Time to first token", series: { ttft_p50: "p50", ttft_p95: "p95" }, format: seconds },
  { title: "Full answer delay", series: { latency_p50: "p50", latency_p95: "p95" }, format: seconds },
  { title: "Batch size", series: { batch_size: "Running" }, format: count, max: "max_batch" },
  { title: "Queue length", series: { queue_length: "Waiting" }, format: count },
  {
    title: "GPU memory",
    series: { gpu_memory_used: "Used" },
    format: gigabytes,
    max: "gpu_memory_total",
  },
];

function useMetrics() {
  const [samples, setSamples] = useState([]);
  const [status, setStatus] = useState("connecting");
  useEffect(() => {
    // On its own address the page is always open, so only a real visitor should wake the GPU.
    let lastActive = API ? -Infinity : Date.now();
    let waiting = false;
    let skip = 0;
    const active = () => (lastActive = Date.now());
    async function poll() {
      if (waiting || skip-- > 0) return; // a cold start can hold the first request for a minute
      // Every poll counts as traffic, so a forgotten tab would keep a paid GPU running all day.
      if (document.hidden || Date.now() - lastActive > IDLE_LIMIT) return setStatus("paused");
      waiting = true;
      setStatus((s) => (s === "paused" ? "connecting" : s));
      try {
        const r = await fetch(`${API}/metrics`);
        if (!r.ok) throw new Error(r.status);
        const sample = { ...(await r.json()), time: Date.now() };
        setSamples((old) => [...old.slice(1 - HISTORY), sample]);
        setStatus("live");
      } catch {
        setStatus("offline");
        skip = RETRY;
      }
      waiting = false;
    }
    poll();
    const timer = setInterval(poll, 1000);
    const events = ["pointermove", "pointerdown", "keydown", "scroll", "visibilitychange"];
    events.forEach((e) => document.addEventListener(e, active));
    return () => {
      clearInterval(timer);
      events.forEach((e) => document.removeEventListener(e, active));
    };
  }, []);
  return { samples, status };
}

function LiveCharts({ samples }) {
  const now = samples.at(-1);
  return (
    <section>
      <h2>Inside the engine right now</h2>
      <p className="intro">
        {now.model} in {now.mode} mode. Rates and delays cover the last 60 seconds.
      </p>
      <div className="charts">
        {CHARTS.filter((c) => Object.keys(c.series)[0] in now).map((c) => (
          <LineChart key={c.title} {...c} max={c.max && now[c.max]} samples={samples} />
        ))}
      </div>
      <p className="note">
        Since it started: {count(now.completed)} finished, {count(now.cancelled)} cancelled, {count(now.rejected)}{" "}
        turned away, {count(now.failed)} failed.
      </p>
    </section>
  );
}

export default function App() {
  const { samples, status } = useMetrics();
  const [mode, setMode] = useState("continuous");
  const now = samples.at(-1);
  const online = Boolean(now) && status !== "offline";

  // If the server goes away, the board falls back to the simulation.
  useEffect(() => {
    if (!online) setMode((m) => (m === "live" ? "continuous" : m));
  }, [online]);

  return (
    <main>
      <div className="hero">
        <div className="pitch">
          <p className="name">tinyserve</p>
          <h1>One GPU, everyone at once.</h1>
          <p className="intro">
            tinyserve runs one language model for many people at the same time. Each row is one person’s answer, and
            every step adds one tile to all of them.
          </p>
          <Chat status={status} online={online} onSend={() => setMode("live")} />
        </div>
        <Board live={online ? now : null} mode={mode} setMode={setMode} />
      </div>
      <Benchmarks />
      <section className="steps">
        <h2>One step of the engine</h2>
        <p className="intro">It repeats these four things many times a second, for as long as anyone is waiting.</p>
        <ol>
          <li>
            <h3>Clear</h3>
            <p>Finished answers leave. The last row slides into the gap, so the GPU never works on empty rows.</p>
          </li>
          <li>
            <h3>Admit</h3>
            <p>People at the front of the queue take the free rows. If the queue is full, they hear so at once.</p>
          </li>
          <li>
            <h3>Read</h3>
            <p>New questions are read in one go and remembered, so no word is ever processed twice.</p>
          </li>
          <li>
            <h3>Write</h3>
            <p>Every row gets its next token from the same pass over the model. That sharing is where the speed is.</p>
          </li>
        </ol>
      </section>
      {online && <LiveCharts samples={samples} />}
      <footer>
        <p>The model code, cache and scheduler are written from scratch in Python and PyTorch by Jovan Moris D.</p>
      </footer>
    </main>
  );
}
