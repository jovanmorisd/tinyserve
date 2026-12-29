import { useEffect, useState } from "react";
import Chat from "./Chat.jsx";
import LineChart from "./LineChart.jsx";

const HISTORY = 120; // one sample a second, so two minutes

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
  const [online, setOnline] = useState(true);
  useEffect(() => {
    let timer;
    let stopped = false;
    async function poll() {
      try {
        const r = await fetch("/metrics", { signal: AbortSignal.timeout(5000) });
        if (!r.ok) throw new Error(r.status);
        const sample = { ...(await r.json()), time: Date.now() };
        if (stopped) return;
        setSamples((old) => [...old.slice(1 - HISTORY), sample]);
        setOnline(true);
      } catch {
        if (!stopped) setOnline(false);
      }
      if (!stopped) timer = setTimeout(poll, 1000);
    }
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);
  return { samples, online };
}

export default function App() {
  const { samples, online } = useMetrics();
  const now = samples.at(-1);
  return (
    <main>
      <header>
        <h1>tinyserve</h1>
        <p role="status">
          {!online ? "⚠ Server not reachable, retrying" : now ? `${now.model} · ${now.mode} batching` : "Connecting"}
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
