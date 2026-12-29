import assert from "node:assert/strict";
import test from "node:test";
import { SEATS, Sim } from "./sim.js";

function seeded(seed) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647;
}

function run(mode) {
  const sim = new Sim(mode, seeded(7));
  for (let i = 0; i < 300; i++) {
    sim.step();
    assert.equal(new Set(sim.running.map((r) => r.id)).size, sim.running.length);
    assert.ok(sim.running.every((r) => r.output <= r.limit));
  }
  return sim.usage;
}

test("continuous wastes no rows, fixed batches waste some, one at a time wastes most", () => {
  assert.equal(run("continuous"), 1);
  const fixed = run("static");
  assert.ok(fixed > 0.3 && fixed < 0.8, `fixed batches used ${fixed}`);
  assert.ok(Math.abs(run("one") - 1 / SEATS) < 1e-9);
});

test("your request joins at the next step, unless a fixed batch is running", () => {
  for (const [mode, joins] of [["continuous", true], ["static", false]]) {
    const sim = new Sim(mode, seeded(3));
    sim.step();
    sim.running[0].output = sim.running[0].limit; // one row finishes
    const mine = sim.submit(true);
    sim.step();
    assert.equal(sim.running.includes(mine), joins, mode);
  }
});
