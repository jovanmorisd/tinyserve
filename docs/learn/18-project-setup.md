# 18. pyproject.toml and ci.yml: project setup

**What they are for:** saying what the project needs, and testing it on every change.

**You will learn:** Python packaging and continuous integration (CI).

## How it works

**`pyproject.toml`** lists the name, licence, dependencies and tool settings.
`pip install -e ".[dev]"` installs the project so that your edits take effect at once, along with the
test tools.

**`ci.yml`** tells GitHub to run on every pull request and every push to `main`:

1. install a CPU-only PyTorch, which is much smaller than the GPU one
2. install the project
3. check style with `ruff`
4. run all tests with `pytest`

The GPU test skips itself there, because GitHub's free machines have no GPU. Run `pytest` on your
laptop before a pull request to cover it. CI starts working once the project is on GitHub.

## Interview questions

- **What is CI for?** It catches a broken change before it reaches `main`.
- **What can this CI not catch?** Anything that only fails on a GPU, like the bug in guide 01.
