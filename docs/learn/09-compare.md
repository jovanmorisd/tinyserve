# 09. compare.py: the experiment

**What it is for:** one command that runs the same test against every server.

**You will learn:** how to run a controlled experiment, where only one thing changes at a time.

## How it works

For each server it starts the program, waits until `/health` answers, runs the load test, and stops
it. If one server fails, the rest still run, and the script ends with an error that names it. At the
end it calls `report.py`.

The order naive, serial, static, continuous adds one idea at a time. The step from serial to static
is the value of batching. The step from static to continuous is the value of letting requests join
early.

## Keeping vLLM's comparison fair

It gets the same GPU, FP16, batch limit and length limit. Prefix caching is off, because prompts are
reused between runs and our engine has no such cache. vLLM pins its own PyTorch version, so it lives
in a separate environment.

## Try it

`python benchmarks/compare.py --model dummy-model --price 0.59 --users 1 8 --max-batch 8 --out benchmarks/smoke`

## Interview questions

- **Why might vLLM be faster?** It has paged memory, compiled GPU code and years of tuning.
- **Is this fair to vLLM?** It is fair for equal settings. With its own best settings and prefix
  caching on, vLLM could do better, so say that when you quote the result.
- **Why do naive and serial stop at 16 users?** They run one request at a time, so more users only
  make the queue longer.
