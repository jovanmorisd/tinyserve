# 14. App.jsx: the live dashboard

**What it is for:** showing what the server is doing right now.

**You will learn:** polling, React state and effects, and how a web page can cost you money.

## How it works

- **`CHARTS`** is a list that describes each chart: title, which numbers, and how to format them. To
  add a chart, add a line.
- **`useMetrics`** asks `/metrics` for new numbers once a second and keeps the last 120 samples.
- **`App`** shows the status, the charts and the chat box.

## The cost trap

A cloud GPU stops only when nobody sends requests, and every poll is a request. One forgotten tab
could keep a paid GPU running all day. So polling pauses when the tab is hidden, or after five
minutes without the mouse, keyboard or scrolling.

## Try it

Start the server, open the page and run the load test. Then switch tabs for a few seconds and look at
the line at the top as you come back.

## Interview questions

- **Why polling and not a WebSocket?** One small request a second is simpler and good enough here.
- **What does the function returned from `useEffect` do?** It cleans up: it stops the timer and removes
  the listeners when the component goes away.
