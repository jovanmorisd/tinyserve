# 16. Chat.jsx: the chat box

**What it is for:** trying the model from the browser and seeing the answer appear as it is written.

**You will learn:** how to read a streamed response and how to stop one.

## How it works

- **`streamAnswer`** sends the conversation and reads the reply piece by piece.
- **`SYSTEM`** is a short instruction sent before the conversation. Without it, this small model often
  refuses harmless questions when thinking is off.
- **`Chat`** keeps the messages and adds each piece to the last one.
- **`EXAMPLES`** are three questions you can click, shown until the first message.
- **Stop** aborts the request. The server notices, cancels it and frees the cache row.
- The whole conversation is sent every time, because the server remembers nothing between requests.

## The detail people get wrong

Network chunks do not line up with messages. One chunk can end in the middle of an event. The code
splits on blank lines and keeps the last, unfinished part in `buffer` until the rest arrives.

If a request fails before any text arrives, your message goes back into the box, so nothing is lost.

## Try it

Ask for a long story, press Stop, and look at the "cancelled" count under the charts. Your row also
flies off the 3D board.

## Interview question

- **Why does a long chat get slower to start?** The full history is read again each time. Prefix
  caching would fix that, and it is on the "later" list.
