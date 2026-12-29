import { useEffect, useState } from "react";
import Chat from "./Chat.jsx";
import LineChart from "./LineChart.jsx";

const HISTORY = 120; // one sample a second, so two minutes
const IDLE_LIMIT = 5 * 60 * 1000;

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
    let lastActive = Date.now();
    let waiting = false;
    const active = () => (lastActive = Date.now());
    async function poll() {
      if (waiting) return; // a cold start can hold the first request for a minute
      // Every poll counts as traffic, so a forgotten tab would keep a paid GPU running all day.
      if (document.hidden || Date.now() - lastActive > IDLE_LIMIT) return setStatus("paused");
      waiting = true;
      try {
        const r = await fetch("/metrics");
        if (!r.ok) throw new Error(r.status);
        const sample = { ...(await r.json()), time: Date.now() };
        setSamples((old) => [...old.slice(1 - HISTORY), sample]);
        setStatus("live");
      } catch {
        setStatus("offline");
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

const STATUS = {
  connecting: "Connecting. A sleeping server takes a while to wake up.",
  paused: "Paused to save GPU time. Move the mouse to resume.",
  offline: "⚠ Server not reachable, retrying",
};

export default function App() {
  const { samples, status } = useMetrics();
  const now = samples.at(-1);
  return (
    <main>
      <header>
        <h1>tinyserve</h1>
        <p role="status">
          {STATUS[status] ?? `${now.model} · ${now.mode} mode`}
        </p>
      </header>
      <div className="layout">
        <section aria-label="Live metrics">
          <div className="charts">
            {CHARTS.filter((c) => !now || Object.keys(c.series)[0] in now).map((c) => (
              <LineChart key={c.title} {...c} max={c.max && now?.[c.max]} samples={samples} />
            ))}
          </div>
          {now && (
            <p className="note">
              Rates and delays cover the last 60 seconds. Since startup: {count(now.completed)} finished,{" "}
              {count(now.cancelled)} cancelled, {count(now.rejected)} turned away, {count(now.failed)} failed.
            </p>
          )}
        </section>
        <Chat />
      </div>
    </main>
  );
}
