import { useState } from "react";

// Written by benchmarks/report.py. Until a full benchmark has run there is nothing here to show.
const files = import.meta.glob("../../benchmarks/results/summary.json", { eager: true });
const summary = Object.values(files)[0]?.default;

const NAMES = {
  naive: ["Baseline", "One person at a time, starting over for every token"],
  serial: ["With a KV cache", "Remembers what it has already read"],
  static: ["Fixed batches", "Many people, but they all start together"],
  continuous: ["tinyserve", "Many people, joining and leaving at any step"],
  vllm: ["vLLM", "A widely used open-source engine, for comparison"],
};

export default function Benchmarks() {
  const levels = summary ? [...new Set(summary.rows.map((r) => r.users))].sort((a, b) => a - b) : [];
  // Start where the most servers were tested, so the comparison is complete.
  const tested = (n) => summary.rows.filter((r) => r.users === n).length;
  const [users, setUsers] = useState(levels.findLast((n) => levels.every((m) => tested(n) >= tested(m))));
  if (!summary) return null;

  const rows = summary.rows.filter((r) => r.users === users && r.tokens_per_second);
  const most = Math.max(...summary.rows.map((r) => r.tokens_per_second ?? 0));
  return (
    <section className="bench">
      <h2>What each idea is worth</h2>
      <p className="intro">
        The same questions, sent to each server on one {summary.gpu.split(",")[0]} running {summary.model}. Longer bars
        are faster.
      </p>
      <div className="modes" role="group" aria-label="People asking at once">
        {levels.map((n) => (
          <button key={n} aria-pressed={n === users} onClick={() => setUsers(n)}>
            {n === 1 ? "1 person" : `${n} people`}
          </button>
        ))}
      </div>
      <table>
        <thead>
          <tr>
            <th>Server</th>
            <th>Tokens per second</th>
            <th>Typical wait for the first word</th>
            <th>GPU cost of 1,000 answers</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name} className={r.name}>
              <th scope="row">
                {NAMES[r.name][0]}
                <small>{NAMES[r.name][1]}</small>
              </th>
              <td>
                <span className="bar" style={{ width: `${(r.tokens_per_second / most) * 70}%` }} />
                {Math.round(r.tokens_per_second)}
              </td>
              <td data-label="First word">{r.ttft_p50 < 10 ? r.ttft_p50.toFixed(2) : r.ttft_p50.toFixed(0)} s</td>
              <td data-label="1,000 answers">${((summary.price / 3600 / r.requests_per_second) * 1000).toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note">
        Baseline and KV cache handle one person at a time, so they were not tested beyond 16 people. Cost assumes a
        fully busy GPU at ${summary.price} an hour.
      </p>
    </section>
  );
}
