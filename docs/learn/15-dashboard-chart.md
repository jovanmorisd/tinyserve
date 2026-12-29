# 15. LineChart.jsx: a chart without a library

**What it is for:** drawing one small line chart with a hover readout.

**You will learn:** how charts turn data into positions on the screen.

## How it works

- `x(i)` spreads the samples evenly across the width.
- `y(v)` turns a value into a height. SVG counts from the top, so it is `H - (v / top) * H`.
- `path(key)` joins the points: `M` means move there, `L` means draw a line there.
- Moving the pointer finds the nearest sample and shows its value and age.

**Missing is not zero.** Before the first request finishes there is no delay to show. The line has a
gap there instead of a false zero.

**A fixed top where it helps.** Batch size and GPU memory are drawn against their limit, so a full
chart really means full.

## Interview questions

- **Why no chart library?** A few lines of SVG do the job, and the page stays small.
- **How is it readable for colour-blind users?** Blue and orange were chosen to be easy to tell apart,
  and each value has a text label.
