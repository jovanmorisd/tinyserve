# 11. precision_check.py: are the answers still right?

**What it is for:** checking that running in FP16 on a T4 does not damage the answers.

**You will learn:** the difference between FP32, FP16 and BF16.

## The three formats

| Format | Size | Largest value | Precision |
|---|---|---|---|
| FP32 | 4 bytes | about 3 x 10^38 | about 7 digits |
| BF16 | 2 bytes | about 3 x 10^38 | about 2 to 3 digits |
| FP16 | 2 bytes | 65,504 | about 3 to 4 digits |

MiniCPM5 is stored in BF16, which the T4 cannot run natively. FP16 is more precise, but large numbers
overflow. So we have to measure whether it is safe.

## How it works

1. Our engine answers four questions in FP16.
2. Hugging Face's own code, in FP32, reads each answer and says what it would have picked at each step.
3. It reports how often they agree, and how close the call was when they do not.
4. It also runs each question alone and in a batch, to see where the two first differ.

**Why feed it our answer?** If both wrote freely, one different word early on would make everything
after it look wrong. Checking step by step counts only real disagreements.

## Interview questions

- **What does a small "logit gap" mean?** The two best tokens were nearly tied, so either was fine.
- **Which step is most at risk in FP16?** Squaring inside the norm layer, so that part runs in FP32.
