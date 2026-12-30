# 20. Board.jsx, scene.js and sim.js: the 3D board

**What it is for:** letting anyone see continuous batching in a few seconds.

**You will learn:** how to turn data into a 3D scene, and how to keep that scene fast.

## What you are looking at

- One **row** of the tray is one row of the KV cache, so it is one person's answer.
- One **tile** is one token. Pale tiles are the question and bright tiles are the answer.
- When an answer finishes, its tiles fly off and the last row hops into the gap. The engine does the
  same thing with the cache.

## How it works

The work is split so that each file has one job.

- **`sim.js`** is the scheduler from `engine.py` in miniature, with no graphics. It has three modes:
  one at a time, fixed batches and continuous. Its tests are in `sim.test.js`.
- **`scene.js`** only draws. `show(rows, lanes)` tells it what the rows look like now. `render()` moves
  everything a little closer to that state, once per screen frame.
- **`Board.jsx`** connects them. It feeds the scene from the simulation, or from the `rows` list in
  `/metrics` when a real server is running. That list has sizes only, never anyone's text.

**The simulation is not a benchmark.** It shows how many rows are busy. Its speed means nothing, and
the page says "in this simulation" next to the number.

## Why it stays fast

- **One draw call for all tiles.** An `InstancedMesh` sends the tile shape to the graphics card once,
  plus a position and a colour for each copy.
- **Movement depends on time, not frames.** `follow` closes the same share of the gap per second, so a
  60 Hz and a 144 Hz screen look the same.
- The canvas sits outside the page layout. Once it did not, and at one window size the canvas and the
  page kept making each other taller.
- It stops drawing when you scroll past it, and Three.js loads after the text and the chat.
- If the visitor's system asks for less motion, the board holds still until they press Play.
- If the browser has no 3D, the board is left out and the rest of the page still works.

## Try it

Press "Fixed batches" and wait for the short answers to finish. Look at the empty rows: that is wasted
GPU time. Then press "Add your request" and see how long your black tiles wait. Do the same in
"Continuous".

## Interview questions

- **Why does fixed batching waste the GPU?** The batch ends when its longest answer ends, so rows that
  finished early sit empty until then.
- **Why test the simulation?** The page makes a claim with it. The tests check that continuous keeps
  every row busy and that fixed batches do not.
- **Why not draw each tile as its own object?** Hundreds of objects mean hundreds of draw calls every
  frame. Instancing makes it one.
