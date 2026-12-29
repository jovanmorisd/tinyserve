// The scheduler from engine.py in miniature, so the page can show it without a running model.

export const SEATS = 12;

const between = (low, high, random) => low + Math.floor(random() * (high - low + 1));

export class Sim {
  constructor(mode, random = Math.random) {
    Object.assign(this, { mode, random, running: [], waiting: [], nextId: 1, used: [] });
    this.seats = mode === "one" ? 1 : SEATS;
  }

  // Your own request goes to the front, so you can see it join.
  submit(mine = false) {
    const r = this.random;
    const request = {
      id: this.nextId++,
      prompt: between(3, 8, r),
      // Mostly short answers and a few long ones, as with real users.
      limit: r() < 0.25 ? between(16, 22, r) : between(5, 12, r),
      output: 0,
      mine,
    };
    if (mine) this.waiting.unshift(request);
    else this.waiting.push(request);
    return request;
  }

  step() {
    // Drop finished rows, filling each hole with the last one.
    for (let i = 0; i < this.running.length; ) {
      if (this.running[i].output < this.running[i].limit) {
        i++;
        continue;
      }
      const tail = this.running.pop();
      if (i < this.running.length) this.running[i] = tail;
    }
    while (this.waiting.length < SEATS) this.submit();
    if (this.mode !== "static" || this.running.length === 0) {
      while (this.running.length < this.seats) this.running.push(this.waiting.shift());
    }
    for (const r of this.running) r.output++;
    this.used = [...this.used.slice(-59), this.running.length / SEATS];
  }

  get usage() {
    return this.used.length ? this.used.reduce((a, b) => a + b) / this.used.length : 0;
  }
}
