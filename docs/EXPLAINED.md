# How it works, in plain words

Read this next to the code. Each part ends with a question an interviewer could ask.

## 1. What the model does
A language model reads tokens (pieces of words) and gives a score to every possible next token. We
pick one, add it to the text and run the model again. A 100-token answer needs 100 runs.

## 2. KV cache (`KVCache` in model.py)
In attention, each token looks back at all earlier tokens. It compares its *query* with their
*keys*, then mixes their *values*. Keys and values of old tokens never change, so we store them and
run the model only on the newest token.

Cost: 2 (K and V) x 42 layers x 2 KV heads x 128 numbers x 2 bytes = 43,008 bytes per token. That
is about 44 MB for a 1,024-token row.

*Q: Why does a KV cache help? It trades memory for time: each step handles 1 token, not all of them.*

## 3. Why batching helps
To produce one token the GPU must read all 5 GB of weights from its memory. For one request, that
reading takes most of the time and the arithmetic units sit idle. With 32 requests, one read of the
weights serves 32 tokens.

*Q: Why not batch 10,000? Cache memory runs out, and each user's own tokens arrive more slowly.*

## 4. Static and continuous batching (`Engine.step` in engine.py)
Static batching is a bus: it leaves with whoever is aboard, and nobody boards until everyone is off.
One long answer keeps the other seats empty. Continuous batching checks for free seats after every
token. Each step does three things: drop finished requests, admit waiting ones, give everyone a token.

*Q: What if all answers had equal length? Static batching would then waste no seats once a batch is
running, though newcomers would still wait. That is why the load test mixes lengths.*

## 5. Keeping rows packed (`_remove_done`, `move_row`)
Running requests use cache rows 0 to n-1 with no gaps, so the GPU works on one solid block. When row
2 of 8 finishes, the last row is copied into its place.

*Q: Isn't copying slow? It is one row, once per finished request, not once per token.*

## 6. One mask rule (`Llama.forward`)
"A token may look only at positions up to its own." This stops the model seeing the future. It also
hides padding and leftovers from an older request in the same row, as both sit further right.

## 7. Grouped-query attention (`Attention.forward`)
MiniCPM5 has 16 query heads but only 2 KV heads, so 8 query heads share each KV head. That makes the
cache 8 times smaller. We line the 8 queries up as if they were extra tokens, so nothing is copied.

## 8. FP16 on a T4
The weights are stored in BF16. The T4 has no hardware for that, so we convert to FP16, which is more
precise but overflows above 65,504. The norm layer squares numbers, so it runs in FP32.
`benchmarks/precision_check.py` measures whether answers still match FP32.

## 9. Threads (`_loop` in engine.py, `chat` in server.py)
One engine thread owns the GPU. The web server runs on another thread and only adds to a queue or
sets a "cancelled" flag. Tokens come back through `call_soon_threadsafe`. If a client leaves, its
request is cancelled and its row is freed at the next step.

*Q: Why not just use async? A model step would block the event loop, freezing every connection.*

## 10. Saying no (`submit`)
The cache is allocated once at startup, so a running request can never run out of it. When the queue
is full we answer HTTP 429 at once, because a fast "try later" beats a wait that will time out.

## 11. Reading the numbers
- **TTFT**: time to first token, which is how fast it feels.
- **p95**: 95 of 100 requests were at least this fast. Averages hide the slow ones.
- **Throughput against delay**: a bigger batch gives more tokens per second in total, but slower
  ones for each user.

## 12. Autoscaling and your RL project
Modal adds a container when requests per container pass a target, which is a threshold rule like the
HPA baseline in rl-cloud-autoscaling. There, the threshold rule had 0.12% violations on spikes, the
same as PPO, but used more machines on smooth traffic. For one small demo the simple rule is the right choice. A cold
start here plays the role of the VM boot delay there.
