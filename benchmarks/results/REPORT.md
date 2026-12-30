# Benchmark report

- Model: openbmb/MiniCPM5-2B
- GPU: Tesla T4, 580.178.04
- Dates: 2026-12-29T20:35:21Z to 2026-12-29T21:01:53Z
- Cost assumes $0.59 per GPU hour at full load, with no idle time

| Users | Server | Requests/s | Tokens/s | TTFT p50 | TTFT p95 | Delay p50 | Delay p95 | Failed | $ per 1,000 requests |
|--:|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | naive | 0.06 | 9 | 0.07 s | 0.13 s | 8.1 s | 36.3 s | 0 | 2.592 |
| 1 | serial | 0.17 | 24 | 0.06 s | 0.13 s | 3.4 s | 10.2 s | 0 | 0.941 |
| 1 | continuous | 0.18 | 24 | 0.06 s | 0.13 s | 3.4 s | 10.2 s | 0 | 0.936 |
| 1 | vllm | 0.28 | 39 | 0.08 s | 0.15 s | 2.4 s | 6.7 s | 0 | 0.576 |
| 4 | naive | 0.06 | 8 | 43.46 s | 73.75 s | 65.0 s | 95.3 s | 0 | 2.719 |
| 4 | serial | 0.17 | 24 | 18.47 s | 22.20 s | 23.1 s | 30.4 s | 0 | 0.944 |
| 4 | continuous | 0.57 | 77 | 0.14 s | 0.44 s | 4.9 s | 11.1 s | 0 | 0.287 |
| 4 | vllm | 0.91 | 123 | 0.15 s | 0.42 s | 3.6 s | 6.5 s | 0 | 0.181 |
| 16 | naive | 0.07 | 9 | 208.67 s | 246.99 s | 222.7 s | 266.4 s | 0 | 2.356 |
| 16 | serial | 0.18 | 24 | 81.98 s | 92.50 s | 88.0 s | 97.5 s | 0 | 0.927 |
| 16 | continuous | 1.86 | 248 | 0.17 s | 1.76 s | 7.3 s | 12.9 s | 0 | 0.088 |
| 16 | vllm | 2.61 | 349 | 0.18 s | 1.27 s | 5.1 s | 9.2 s | 0 | 0.063 |
| 32 | continuous | 2.75 | 376 | 0.17 s | 3.20 s | 8.9 s | 16.3 s | 0 | 0.059 |
| 32 | vllm | 3.49 | 476 | 0.23 s | 2.25 s | 7.6 s | 13.3 s | 0 | 0.047 |
| 64 | continuous | 4.23 | 571 | 0.25 s | 6.42 s | 12.3 s | 24.1 s | 0 | 0.039 |
| 64 | vllm | 4.96 | 670 | 0.35 s | 3.94 s | 11.2 s | 20.1 s | 0 | 0.033 |

## Server commands

```
naive: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode naive --max-batch 64 --max-len 1024 --port 8100
serial: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode serial --max-batch 64 --max-len 1024 --port 8100
continuous: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode continuous --max-batch 64 --max-len 1024 --port 8100
vllm: /tmp/vllm/bin/vllm serve openbmb/MiniCPM5-2B --dtype float16 --port 8100 --max-num-seqs 64 --max-model-len 1024 --no-enable-prefix-caching
```
