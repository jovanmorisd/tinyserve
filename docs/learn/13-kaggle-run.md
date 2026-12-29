# 13. kaggle_run.py: borrowing a free T4

**What it is for:** running the benchmark on Kaggle's free GPU, from your laptop.

**You will learn:** how to send a job to a remote machine in a way that can be repeated.

## How it works

1. It packs the project's code into one compressed file.
2. It puts that inside a small script, `JOB`, so the project does not need to be public.
3. It uploads the script to Kaggle as a **private** notebook with a T4.
4. On Kaggle, the script unpacks the code, installs packages, runs the precision check, sets up vLLM
   in its own environment, and runs `compare.py`.

Kaggle gives two T4s. `CUDA_VISIBLE_DEVICES=0` makes every server in the speed test use just one.

## Commands

```bash
python benchmarks/kaggle_run.py --user <you> --price 0.59 --quick
uvx kaggle kernels status <you>/tinyserve-benchmark
uvx kaggle kernels output <you>/tinyserve-benchmark -p benchmarks/results
```

Use `--quick` first. It finds setup mistakes in a short run instead of a long one. Only files known to
git are sent, so commit first.

## Interview question

- **Why not just use a notebook?** A script can be reviewed, versioned and rerun in exactly the same
  way.
