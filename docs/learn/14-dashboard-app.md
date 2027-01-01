# 14. App.jsx: the website

**What it is for:** putting the page together, and fetching live numbers from the server.

**You will learn:** polling, React state and effects, and how a web page can cost you money.

## How it works

- **`CHARTS`** is a list that describes each chart: title, which numbers, and how to format them. To
  add a chart, add a line.
- **`useMetrics`** asks `/metrics` for new numbers once a second and keeps the last 120 samples.
- **`App`** lays out the page: the title and chat on the left, the 3D board in the
  middle and its controls on the right, then the benchmark, the four steps
  and the live charts.
- **Offline is normal.** With no server, the page shows a simulation and hides the live charts. It
  tries again every ten seconds.
- **`Benchmarks.jsx`** reads `benchmarks/results/summary.json`, which `report.py` writes. While that
  file is missing the section stays hidden, so the page can never show a made-up number.

## The cost trap

A cloud GPU stops only when nobody sends requests, and every poll is a request. One forgotten tab
could keep a paid GPU running all day. So polling pauses when the tab is hidden, or after five
minutes without the mouse, keyboard or scrolling.

## Two addresses

The public page is on GitHub Pages and the model is on Modal. A page on the GPU server itself could not
open until the GPU was awake, so visitors would stare at a blank tab for a minute.

- `api.js` holds the model's address. It is set when the page is built, in `pages.yml`. When it is empty,
  the page calls the server it came from.
- There the page waits for the first movement or tap before it calls the model, so a link preview or a
  search engine does not wake a paid GPU.
- Browsers block calls to another address by default. The server allows this one page with CORS, through
  the `website` option of `create_app`.

## Try it

Start the server, open the page and run the load test. Then stop the server and watch
the board change from the live requests to the simulation.

## Interview questions

- **Why polling and not a WebSocket?** One small request a second is simpler and good enough here.
- **What does the function returned from `useEffect` do?** It cleans up: it stops the timer and removes
  the listeners when the component goes away.
