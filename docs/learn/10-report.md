# 10. report.py: turning results into a table

**What it is for:** reading the raw files and writing `REPORT.md`.

**You will learn:** how to turn measurements into cost, and how to avoid unfair comparisons.

## How it works

- It reads one JSON file per server.
- It **refuses to compare** results from different models or GPUs.
- It writes a table with one row per server and user count, then lists the exact commands.
- It writes the same numbers to `summary.json`, which the website reads.

## The cost sum

```
cost per 1,000 requests = price per hour / 3600 / requests per second x 1000
```

At $0.59 an hour and 2 requests a second: 0.59 / 3600 / 2 x 1000 = **$0.082**.

This assumes the GPU is busy all the time. Real servers have quiet hours, so the true cost is higher.

## Try it

Run the sum for 0.5 requests a second. (About $0.33.)

## Interview questions

- **How does batching cut the cost?** The GPU costs the same per hour, but answers more requests.
- **Why save raw results too?** Anyone can check the table, or work out a new number later.
