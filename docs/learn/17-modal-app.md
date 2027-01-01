# 17. modal_app.py: the cloud demo

**What it is for:** running the server on Modal, which rents GPUs by the second.

**You will learn:** serverless GPUs, cold starts, and how to keep the cost under control.

**Status:** written, but not deployed or tested on Modal yet. The steps are in
[modal-setup.html](../modal-setup.html).

## How it works

- **`WEBSITE`** is the only other address whose page may call this server.
- **`image`** describes the machine: Python packages, our code, the dashboard and the model weights.
  The weights are stored in the image, so a new machine does not download 5 GB each time.
- **`web`** calls the same `build` function that your laptop uses.
- **`scaledown_window=120`** switches the GPU off after two minutes without requests.
- **`max_containers=1`** means one GPU at most, however many visitors come.
- **`rate_limit=30`** allows 30 requests a minute.

The **workspace budget** you set on Modal's site is the only hard limit on spending.

## Interview questions

- **What is a cold start?** The wait while a new machine starts and loads the model. It is the price of
  paying nothing while idle.
- **How would you scale it?** Raise `max_containers`. Modal then adds a machine when each has more than
  `target_inputs` requests. That is a threshold rule, like the baseline in your RL project.
- **What breaks with two machines?** The rate limit and the live metrics are kept in each machine's own
  memory, so they would need shared storage.
