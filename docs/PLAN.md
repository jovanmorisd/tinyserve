# Plan

## Phase 1: a simple server
- [ ] Project setup: package layout, .gitignore, licence, pytest, GitHub Actions
- [ ] Load the model on a Kaggle T4 and generate text
- [ ] API endpoint that serves one request at a time, with streamed output
- [ ] Load-test script that records throughput and delay

Done when: a clean clone works from the README, and the baseline numbers are saved.

## Phase 2: the engine
- [ ] KV cache: reuse past work instead of recomputing it for each token
- [ ] Batch several requests together
- [ ] Continuous batching: requests join and leave while the GPU keeps running
- [ ] Limits on memory and queue length, and handling of cancelled requests
- [ ] Tests that batched output matches one-at-a-time output, under greedy decoding,
      allowing for small floating-point differences

Done when: the engine clearly beats the Phase 1 baseline on the same load test.

## Phase 3: dashboard and benchmarks
- [ ] Live charts: requests per second, tokens per second, time to first token,
      p50 and p95 delay, batch size, queue length, GPU memory
- [ ] Small chat box to try the model
- [ ] Comparison of baseline, our engine and vLLM at rising numbers of users
- [ ] Cost per 1,000 requests, worked out from the GPU price and measured throughput

Done when: the comparison can be rerun with one command. vLLM will probably win.
Report the gap and explain it.

## Phase 4: live demo and write-up
- [ ] Deploy on Modal, with a spending limit and rate limiting on the public link
- [ ] Measure the cold start
- [ ] Autoscaling, using ideas from the RL autoscaling project
- [ ] README with architecture, results, limits, and a short demo video

## Later, only if the rest is finished
- [ ] Speculative decoding with the model's DSpark draft model
- [ ] Prefix caching for shared prompts
- [ ] Quantized weights
