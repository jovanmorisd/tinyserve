import { useState } from "react";

const W = 300;
const H = 90;

export default function LineChart({ title, series, format, max, samples }) {
  const [hover, setHover] = useState(null);
  const keys = Object.keys(series);
  const top = max || Math.max(...samples.flatMap((s) => keys.map((k) => s[k] ?? 0)), 0) * 1.15 || 1;
  const x = (i) => (samples.length > 1 ? (i / (samples.length - 1)) * W : W);
  const y = (v) => H - (v / top) * H;
  // A missing value (no request finished yet) breaks the line instead of drawing a false zero.
  const path = (key) =>
    samples
      .map((s, i) =>
        s[key] == null ? "" : `${samples[i - 1]?.[key] == null ? "M" : "L"}${x(i).toFixed(1)},${y(s[key]).toFixed(1)}`,
      )
      .join("");

  const index = hover == null ? samples.length - 1 : Math.min(hover, samples.length - 1);
  const shown = samples[index];
  const ago = shown ? Math.round((samples.at(-1).time - shown.time) / 1000) : 0;
  const move = (e) => {
    const box = e.currentTarget.getBoundingClientRect();
    setHover(Math.max(0, Math.round(((e.clientX - box.left) / box.width) * (samples.length - 1))));
  };

  return (
    <figure>
      <figcaption>
        <h3>{title}</h3>
        <span>{hover == null ? "now" : `${ago} s ago`}</span>
      </figcaption>
      <dl>
        {keys.map((k, n) => (
          <div key={k}>
            <dt>
              {keys.length > 1 && <i className={`key s${n + 1}`} />}
              {series[k]}
            </dt>
            <dd>
              {shown?.[k] == null ? "–" : format(shown[k])}
              {max ? <small> of {format(max)}</small> : null}
            </dd>
          </div>
        ))}
      </dl>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        aria-hidden="true"
        onPointerMove={move}
        onPointerLeave={() => setHover(null)}
      >
        <line className="axis" x1="0" x2={W} y1={H} y2={H} />
        {hover != null && <line className="axis" x1={x(index)} x2={x(index)} y1="0" y2={H} />}
        {keys.map((k, n) => (
          <path key={k} className={`line s${n + 1}`} d={path(k)} />
        ))}
      </svg>
    </figure>
  );
}
