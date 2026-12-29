# Learning guides

One guide for each file in the project, in the order that makes sense to read them. Open the guide
and the code side by side. Every guide has the same parts: what the file is for, what you will
learn, how it works, something to try, and questions an interviewer could ask.

Start with [00 Big ideas](00-big-ideas.md). It explains the concepts without going into the code.

| Guide | File | You will learn |
|---|---|---|
| [01](01-model.md) | `tinyserve/model.py` | how a Llama model and its KV cache work |
| [02](02-engine.md) | `tinyserve/engine.py` | scheduling and continuous batching |
| [03](03-server.md) | `tinyserve/server.py` | streaming APIs, threads and async |
| [04](04-main.md) | `tinyserve/__main__.py` | how the parts are put together and started |
| [05](05-test-model.md) | `tests/conftest.py`, `tests/test_model.py` | testing model code without a real model |
| [06](06-test-engine.md) | `tests/test_engine.py` | proving that batching does not change answers |
| [07](07-test-server.md) | `tests/test_server.py` | testing streams and clients that hang up |
| [08](08-loadtest.md) | `benchmarks/loadtest.py` | measuring a server fairly |
| [09](09-compare.md) | `benchmarks/compare.py` | controlled experiments |
| [10](10-report.md) | `benchmarks/report.py` | throughput, percentiles and cost |
| [11](11-precision-check.md) | `benchmarks/precision_check.py` | FP32, FP16 and BF16 |
| [12](12-dummy-model.md) | `benchmarks/dummy_model.py` | testing on a small GPU |
| [13](13-kaggle-run.md) | `benchmarks/kaggle_run.py` | running a job on a remote GPU |
| [14](14-dashboard-app.md) | `dashboard/src/App.jsx` | live data in React, and a page that works offline |
| [15](15-dashboard-chart.md) | `dashboard/src/LineChart.jsx` | drawing a chart with plain SVG |
| [16](16-dashboard-chat.md) | `dashboard/src/Chat.jsx` | reading a stream in the browser |
| [17](17-modal-app.md) | `deploy/modal_app.py` | serverless GPUs, cold starts and cost |
| [18](18-project-setup.md) | `pyproject.toml`, `.github/workflows/ci.yml` | packaging and CI |
| [19](19-profile-step.md) | `benchmarks/profile_step.py` | finding what really limits the speed |
| [20](20-board.md) | `dashboard/src/Board.jsx`, `scene.js`, `sim.js` | 3D graphics driven by real data |

## A one-week plan

1. Day 1: guide 00, then explain the KV cache aloud without looking.
2. Day 2: guide 01, with `model.py` open.
3. Day 3: guide 02. Draw three requests moving through the cache rows on paper.
4. Day 4: guides 03 and 04, then start the server and send it a request.
5. Day 5: guides 05 to 07. Break a line on purpose and see which test catches it.
6. Day 6: guides 08 to 13, then read the benchmark report.
7. Day 7: guides 14 to 20, then answer every question without looking.
