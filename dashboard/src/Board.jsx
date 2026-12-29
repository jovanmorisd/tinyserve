import { useEffect, useRef, useState } from "react";
import { SEATS, Sim } from "./sim.js";

const STEP = 300; // milliseconds between steps of the simulation

const MODES = {
  one: {
    label: "One at a time",
    text: "The model finishes one person’s whole answer before it starts the next. Every other row sits empty.",
  },
  static: {
    label: "Fixed batches",
    text: "Everyone starts together, but nobody new gets in until the longest answer is done.",
  },
  continuous: {
    label: "Continuous",
    text: "The moment a row frees up, the next person takes it. This is how tinyserve works.",
  },
  live: {
    label: "Live",
    text: "These are the real requests on the GPU right now. Send a message and watch it join.",
  },
};

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** `live` is the latest /metrics sample, or null when no server is answering. */
export default function Board({ live, mode, setMode }) {
  const canvas = useRef(null);
  const scene = useRef(null);
  const sim = useRef(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [usage, setUsage] = useState(0);
  const [paused, setPaused] = useState(reducedMotion);

  // Three.js is large, so it loads after the text and the chat are on screen.
  useEffect(() => {
    let stop = () => {};
    let cancelled = false;
    import("./scene.js")
      .then(({ createScene }) => {
        if (cancelled) return;
        const s = createScene(canvas.current, { still: reducedMotion() });
        scene.current = s;
        let visible = true;
        let frame = 0;
        const loop = () => {
          s.render();
          frame = visible ? requestAnimationFrame(loop) : 0;
        };
        const seen = new IntersectionObserver(([entry]) => {
          visible = entry.isIntersecting;
          if (visible && !frame) loop();
        });
        const sized = new ResizeObserver(() => s.resize());
        const move = (e) => s.point((e.clientX / innerWidth) * 2 - 1, (e.clientY / innerHeight) * 2 - 1);
        seen.observe(canvas.current);
        sized.observe(canvas.current);
        if (!reducedMotion()) addEventListener("pointermove", move);
        s.resize();
        loop();
        setReady(true);
        stop = () => {
          visible = false;
          cancelAnimationFrame(frame);
          seen.disconnect();
          sized.disconnect();
          removeEventListener("pointermove", move);
          s.dispose();
        };
      })
      .catch(() => setFailed(true)); // no WebGL: the page still works without the picture
    return () => {
      cancelled = true;
      stop();
    };
  }, []);

  function tick() {
    sim.current.step();
    scene.current.show(sim.current.running, SEATS);
    setUsage(sim.current.usage);
  }

  useEffect(() => {
    if (!ready || mode === "live") return;
    sim.current = new Sim(mode);
    scene.current.show([], SEATS);
    // Start in the middle of the action, not with an empty board.
    for (let i = 0; i < 40; i++) sim.current.step();
    tick();
  }, [ready, mode]);

  useEffect(() => {
    if (!ready || mode === "live" || paused) return;
    const timer = setInterval(() => document.hidden || tick(), STEP);
    return () => clearInterval(timer);
  }, [ready, mode, paused]);

  useEffect(() => {
    if (!ready || mode !== "live" || !live) return;
    const rows = live.rows.map(([id, prompt, output]) => ({ id, prompt, output }));
    scene.current.show(rows, live.max_batch, 1000);
  }, [ready, mode, live]);

  if (failed) return null;
  const isLive = mode === "live";
  return (
    <div className="board">
      <canvas
        ref={canvas}
        className={ready ? "ready" : ""}
        role="img"
        aria-label="A tray of coloured tiles. Each row is one person’s answer, and each tile is one token."
      />
      <div className="controls">
        <div className="modes" role="group" aria-label="How requests share the GPU">
          {Object.entries(MODES).map(
            ([key, m]) =>
              (key !== "live" || live) && (
                <button key={key} aria-pressed={mode === key} onClick={() => setMode(key)}>
                  {m.label}
                </button>
              ),
          )}
        </div>
        <p className="explain">{MODES[mode].text}</p>
        <div className="readout">
          <p>
            <strong>{isLive ? `${live?.rows.length ?? 0} of ${live?.max_batch ?? 0}` : `${Math.round(usage * 100)}%`}</strong>
            {isLive ? "rows busy now" : "of rows busy in this simulation"}
          </p>
          {!isLive && (
            <>
              <button className="main" onClick={() => sim.current?.submit(true)} disabled={!ready || paused}>
                Add your request
              </button>
              <button className="quiet" onClick={() => setPaused(!paused)}>
                {paused ? "Play" : "Pause"}
              </button>
            </>
          )}
        </div>
        <p className="key">
          Pale tiles are the question and bright tiles are the answer. {!isLive && "Yours are black."}
        </p>
      </div>
    </div>
  );
}
