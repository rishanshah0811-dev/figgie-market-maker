# 07 · The web demo: playing against the bot live

**In one sentence:** A small web server runs the same Figgie engine in real time, pushes every quote and trade to your browser, and shows MyAgent's hidden reasoning after the bell.

**Why it matters for trading:** Real exchanges are event-driven systems. Orders arrive at any moment, the state changes, and everyone gets the update. Our demo is a tiny version of that.

## How it fits together

Think of a radio call-in show. The **server** is the studio, running the show (the game clock and the bots). Your **browser** is a listener who can also phone in (send an order). A **WebSocket** is an open phone line in both directions: the studio doesn't wait for you to ask, it just talks.

- **Every tick** (a quarter or half second): the bots act, the clock moves, and the server sends you the new **state**.
- **Whenever you click** Bid, Offer, Lift or Hit: your order goes straight into the same engine, and you get the new state back at once.
- **At the bell**: the server sends the **reveal** (the layout, everyone's hands, the payouts, and MyAgent's belief history).

A **lock** makes sure the bots' turn and your click never change the game at the same instant. Without it, two updates could collide, a classic **race condition**.

## Keeping it fair

The page only ever gets `view()`: your hand, your cash, the book, the tape and card counts. The layout and other hands arrive only in `reveal()`, after trading has stopped. A test checks that the live view has no hidden fields.

## Worked example (a real round)

In one test round, I hit Counter's $11 bid on clubs at tick 39. My cash went from $300 to $311, my clubs from 4 to 3, and every quote on the table was wiped. Spades turned out to be the goal (clubs had 12). I ended with 2 spades: $20 + $11 trading − $50 ante = **−$19**. MyAgent's panel showed it trusted Counter **94%** and Noise only **5%**. It had correctly worked out who was worth listening to.

## Interview questions you could be asked

1. **Why use WebSockets instead of the browser asking every second?** The server can push changes the moment they happen, with less delay and fewer wasted requests. That matters when prices move fast.
2. **What's a race condition, and how did you avoid one?** Two things change shared state at the same time and the result depends on timing. A lock lets only one update touch the game at a time.
3. **How do you stop a client from seeing hidden information?** Never send it. The server builds a per-player view, and hidden data only goes out after it stops mattering.
