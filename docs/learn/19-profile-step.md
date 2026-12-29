# 19. profile_step.py: where the time goes

**What it is for:** measuring how much of each step the GPU is really working.

**You will learn:** how to tell a GPU limit from a CPU limit before trying to make anything faster.

## How it works

Python does not do the maths. It tells the GPU to run many small jobs, one after another. This script
measures two things for each batch size:

- `step_ms`: how long one whole step takes
- `gpu_busy_ms`: how long the GPU was working during that step

If the two are close, the GPU is the limit. If the GPU is busy for only part of the step, it is waiting
for Python and PyTorch to hand it the next job.

The total is timed without the profiler, because profiling slows the CPU side down.

## Interview questions

- **How would you cut the CPU part?** Give the GPU fewer, bigger jobs. Compiling the model with
  `torch.compile` joins small ones together, and vLLM's hand-written GPU code does the same.
- **Why measure first?** Making the GPU maths faster would not help if the GPU is mostly waiting.
