# Laptop demo

Shows the real MiniCPM5-2B from your own 4 GB GPU, for free. It uses the GPU only while the server is
running, and the link works only while your laptop is on, awake and online.

## Start it

In PowerShell, in the project folder:

```powershell
.venv\Scripts\python -m tinyserve --model openbmb/MiniCPM5-2B --int8 --max-batch 4 --max-len 1024 --rate-limit 30
```

Wait until it says `Uvicorn running`, then open http://127.0.0.1:8000. Close games and other GPU
programs first. To stop, press Ctrl+C. That frees the GPU.

## What to expect

Checked on the RTX 3050 laptop GPU on 30 December 2026, with a handful of questions:

- It starts in about 15 seconds and uses 3.5 GB of the 4 GB.
- One person gets about 6 tokens a second. Four at once get about 16 in total.
- With thinking off, the bare model refused 3 of 6 harmless questions, such as "Why is the sky blue?".
  The original weights refuse that one too, so the 8-bit conversion is not the cause. The website adds
  a short system message, and then all 6 were answered. Your own API calls need to send one as well.

## Share it

This lets anyone with the link use your laptop's model, so do it only while you are showing the demo.
We use ngrok because Cloudflare's free quick tunnels do not support the streaming our chat needs.

Once:

1. Make a free account at https://ngrok.com
2. Install it: `winget install ngrok.ngrok`
3. Copy your token from the ngrok dashboard and run `ngrok config add-authtoken YOUR_TOKEN`. Keep the
   token private.

Each time, with the server running, in a second window:

```powershell
ngrok http 8000
```

It prints your public link. Press Ctrl+C to take it offline.

## Limits

- Visitors first see an ngrok warning page and have to click through. That is normal on the free plan.
- ngrok's free plan listed 1 GB and 20,000 requests a month in December 2026. An open dashboard makes
  one request a second, so about 5.5 hours of open tabs use that up. Close the tab when you finish.
- Four people can be answered at once. Others wait their turn.
- For your resume, link a recorded video. A laptop link is offline most of the time.
