# Benchmark report

- Model: openbmb/MiniCPM5-2B
- GPU: Tesla T4, 580.178.04
- Dates: 2026-12-30T04:15:58Z to 2026-12-30T04:34:54Z
- Cost assumes $0.59 per GPU hour at full load, with no idle time

| Users | Server | Requests/s | Tokens/s | TTFT p50 | TTFT p95 | Delay p50 | Delay p95 | Failed | $ per 1,000 requests |
|--:|---|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | naive | 0.07 | 9 | 0.07 s | 0.13 s | 7.6 s | 35.5 s | 0 | 2.519 |
| 1 | serial | 0.16 | 22 | 0.06 s | 0.14 s | 3.6 s | 10.9 s | 0 | 1.004 |
| 1 | static | 0.16 | 22 | 0.06 s | 0.13 s | 3.8 s | 11.4 s | 0 | 1.030 |
| 1 | continuous | 0.15 | 21 | 0.06 s | 0.14 s | 3.9 s | 11.6 s | 0 | 1.071 |
| 1 | vllm | 0.33 | 44 | 0.08 s | 0.15 s | 1.9 s | 5.4 s | 0 | 0.503 |
| 4 | naive | 0.06 | 9 | 41.98 s | 71.28 s | 62.2 s | 75.9 s | 0 | 2.597 |
| 4 | serial | 0.16 | 22 | 19.64 s | 23.60 s | 24.6 s | 32.3 s | 0 | 1.003 |
| 4 | static | 0.36 | 49 | 0.43 s | 10.32 s | 9.3 s | 20.4 s | 0 | 0.458 |
| 4 | continuous | 0.51 | 69 | 0.13 s | 0.43 s | 5.7 s | 12.5 s | 0 | 0.324 |
| 4 | vllm | 0.93 | 127 | 0.15 s | 0.42 s | 3.2 s | 6.5 s | 0 | 0.176 |
| 16 | naive | 0.07 | 10 | 199.93 s | 238.20 s | 212.9 s | 253.9 s | 0 | 2.253 |
| 16 | serial | 0.16 | 22 | 89.34 s | 100.20 s | 95.1 s | 106.7 s | 0 | 1.006 |
| 16 | static | 1.19 | 159 | 3.99 s | 11.54 s | 11.7 s | 19.4 s | 0 | 0.137 |
| 16 | continuous | 1.69 | 226 | 0.18 s | 1.69 s | 8.0 s | 14.1 s | 0 | 0.097 |
| 16 | vllm | 2.68 | 358 | 0.18 s | 1.32 s | 5.0 s | 9.1 s | 0 | 0.061 |
| 32 | static | 2.00 | 273 | 5.29 s | 11.84 s | 13.9 s | 22.6 s | 0 | 0.082 |
| 32 | continuous | 2.50 | 340 | 0.19 s | 3.37 s | 9.7 s | 17.5 s | 0 | 0.066 |
| 32 | vllm | 3.55 | 484 | 0.23 s | 2.27 s | 7.3 s | 13.2 s | 0 | 0.046 |
| 64 | static | 3.22 | 435 | 7.51 s | 12.72 s | 17.2 s | 28.0 s | 0 | 0.051 |
| 64 | continuous | 4.03 | 545 | 0.23 s | 5.77 s | 12.8 s | 24.2 s | 0 | 0.041 |
| 64 | vllm | 4.94 | 667 | 0.35 s | 4.06 s | 11.3 s | 20.5 s | 0 | 0.033 |

## Server commands

```
naive: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode naive --max-batch 64 --max-len 1024 --port 8100
serial: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode serial --max-batch 64 --max-len 1024 --port 8100
static: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode static --max-batch 64 --max-len 1024 --port 8100
continuous: /usr/bin/python3 -m tinyserve --model openbmb/MiniCPM5-2B --mode continuous --max-batch 64 --max-len 1024 --port 8100
vllm: /tmp/vllm/bin/vllm serve openbmb/MiniCPM5-2B --dtype float16 --port 8100 --max-num-seqs 64 --max-model-len 1024 --no-enable-prefix-caching
```
