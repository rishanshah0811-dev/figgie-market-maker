/*
  How this file works
  -------------------
  1. "Deal me in" opens a WebSocket to /ws. The server pushes a "state"
     message every tick and after every action.
  2. render(state) updates the four suit pillars, the clock, cash, players
     and tape. Pillars are built ONCE and then updated in place, so a price
     you're typing doesn't vanish when the next tick arrives.
  3. Buttons and the quick-order bar send small JSON actions, e.g.
     {action: "bid", suit: 1, price: 7}.
  4. When the bell rings the server sends "reveal": we flip the suits, show
     payouts, and draw MyAgent's belief in each suit over time.
*/

const SUITS = [
  { sym: "♠", name: "spades", key: "s", red: false },
  { sym: "♣", name: "clubs", key: "c", red: false },
  { sym: "♥", name: "hearts", key: "h", red: true },
  { sym: "♦", name: "diamonds", key: "d", red: true },
];
const SEAT_COLORS = ["var(--brass)", "#c9b8f0", "#8fbf7a", "#8fb3c9"];
const $ = (id) => document.getElementById(id);

let ws = null;
let state = null;
let seenTrades = 0;
let lastClockAt = 0;

// ------------------------------------------------------------- pillars

function buildPit() {
  const pit = $("pit");
  pit.innerHTML = "";
  SUITS.forEach((s, i) => {
    const el = document.createElement("article");
    el.className = `pillar ${s.red ? "red" : "black"}`;
    el.id = `p${i}`;
    el.setAttribute("aria-label", s.name);
    el.innerHTML = `
      <div class="suit-head">
        <span class="glyph" aria-hidden="true">${s.sym}</span>
        <div class="hold"><b id="h${i}">0</b><span>you hold</span></div>
      </div>
      <div class="pips" id="pips${i}" aria-hidden="true"></div>
      <div class="book">
        <div class="quote empty" id="o${i}">
          <span class="side-lbl">offer</span>
          <span><span class="px">—</span><span class="who"></span></span>
          <span class="acts"></span>
        </div>
        <div class="quote empty" id="b${i}">
          <span class="side-lbl">bid</span>
          <span><span class="px">—</span><span class="who"></span></span>
          <span class="acts"></span>
        </div>
      </div>
      <div class="last mono" id="last${i}"></div>
      <div class="entry">
        <input type="number" min="1" max="200" inputmode="numeric" id="in${i}"
               placeholder="$ price" aria-label="${s.name} price">
        <button class="btn" type="button" data-act="bid" data-suit="${i}">Bid</button>
        <button class="btn" type="button" data-act="offer" data-suit="${i}">Offer</button>
      </div>`;
    pit.appendChild(el);
  });
  pit.addEventListener("click", onPitClick);
  pit.addEventListener("keydown", (e) => {
    if (e.target.matches("input") && e.key === "Enter") {
      e.preventDefault();
      const suit = Number(e.target.id.slice(2));
      // Enter = bid by default; Shift+Enter = offer.
      sendQuote(e.shiftKey ? "offer" : "bid", suit);
    }
  });
}

function onPitClick(e) {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  const suit = Number(btn.dataset.suit);
  const act = btn.dataset.act;
  if (act === "bid" || act === "offer") sendQuote(act, suit);
  else if (act === "cancel") send({ action: "cancel", suit, side: btn.dataset.side });
  else send({ action: act, suit });
}

function sendQuote(kind, suit) {
  const input = $(`in${suit}`);
  const price = Number(input.value);
  if (!Number.isInteger(price) || price < 1) {
    toast("Type a whole-dollar price first");
    input.focus();
    return;
  }
  send({ action: kind, suit, price });
}

function renderQuote(el, q, side, suitIdx) {
  const px = el.querySelector(".px");
  const who = el.querySelector(".who");
  const acts = el.querySelector(".acts");
  const key = q ? `${q.price}:${q.player}` : "";
  if (el.dataset.key !== key) {
    el.classList.remove("changed");
    void el.offsetWidth; // restart the animation
    if (q) el.classList.add("changed");
    el.dataset.key = key;
  }
  el.classList.toggle("empty", !q);
  el.classList.toggle("mine", !!q && q.player === 0);
  px.textContent = q ? `$${q.price}` : "—";
  who.textContent = q ? state.names[q.player] : "";
  let html = "";
  if (q && q.player === 0) {
    html = `<button class="btn x" type="button" data-act="cancel" data-side="${side}" data-suit="${suitIdx}" aria-label="Cancel my ${side}">✕</button>`;
  } else if (q && side === "offer") {
    const ok = state.cash >= q.price;
    html = `<button class="btn take" type="button" data-act="buy" data-suit="${suitIdx}" ${ok ? "" : "disabled"}>Lift</button>`;
  } else if (q) {
    const ok = state.hand[suitIdx] > 0;
    html = `<button class="btn take" type="button" data-act="sell" data-suit="${suitIdx}" ${ok ? "" : "disabled"}>Hit</button>`;
  }
  // Only touch the DOM when it changes, so keyboard focus survives each tick.
  if (acts.dataset.html !== html) {
    acts.innerHTML = html;
    acts.dataset.html = html;
  }
}

// --------------------------------------------------------------- render

function render(s) {
  state = s;
  const left = Math.max(0, (s.ticks - s.tick) * s.tick_seconds);
  lastClockAt = performance.now();
  setClock(left, s.ticks * s.tick_seconds);

  $("cash").textContent = `$${s.cash}`;
  const pnl = $("pnl");
  pnl.textContent = `cash ${s.cash - (s.start_cash - s.ante) >= 0 ? "+" : ""}${s.cash - (s.start_cash - s.ante)} from trading`;
  pnl.className = `mono pnl ${s.cash >= s.start_cash - s.ante ? "up" : "down"}`;

  s.book.forEach((b, i) => {
    $(`h${i}`).textContent = s.hand[i];
    const pips = $(`pips${i}`);
    if (pips.childElementCount !== s.hand[i]) {
      pips.innerHTML = '<span class="pip"></span>'.repeat(s.hand[i]);
    }
    renderQuote($(`o${i}`), b.offer, "offer", i);
    renderQuote($(`b${i}`), b.bid, "bid", i);
  });

  // Players
  $("players").innerHTML = s.names
    .map(
      (n, p) => `<li class="${p === 0 ? "you" : ""}"><span class="dot" style="background:${SEAT_COLORS[p]}"></span>
        <span>${n}</span><span class="mono dim">${s.card_counts[p]} cards</span></li>`,
    )
    .join("");

  // New trades: flash pillars and prepend to the tape.
  const newCount = s.n_trades - seenTrades;
  if (newCount > 0) {
    const fresh = s.trades.slice(-Math.min(newCount, s.trades.length));
    const tape = $("tape");
    fresh.forEach((t) => {
      const p = $(`p${t.suit}`);
      p.classList.remove("flash");
      void p.offsetWidth;
      p.classList.add("flash");
      $(`last${t.suit}`).textContent = `last $${t.price} · ${s.names[t.seller]} → ${s.names[t.buyer]}`;
      const li = document.createElement("li");
      const su = SUITS[t.suit];
      li.innerHTML = `<span class="s ${su.red ? "red" : ""}">${su.sym}</span><span>$${t.price}</span>
        <span class="flow"><b>${s.names[t.buyer]}</b> bought from <b>${s.names[t.seller]}</b></span>`;
      tape.prepend(li);
      if (t.buyer === 0 || t.seller === 0) {
        toast(t.buyer === 0 ? `You bought ${su.sym} at $${t.price}` : `You sold ${su.sym} at $${t.price}`, true);
      }
    });
    seenTrades = s.n_trades;
  }
  $("ntrades").textContent = s.n_trades ? `· ${s.n_trades}` : "";
  if (s.error) toast(s.error);
}

function setClock(left, total) {
  const m = Math.floor(left / 60);
  const sec = Math.floor(left % 60);
  const el = $("clock");
  el.textContent = `${m}:${String(sec).padStart(2, "0")}`;
  el.classList.toggle("urgent", left <= 10 && left > 0);
  $("clock-fill").style.transform = `scaleX(${total ? left / total : 0})`;
}

// Smooth the clock between server ticks.
function clockLoop() {
  if (state) {
    const elapsed = (performance.now() - lastClockAt) / 1000;
    const left = Math.max(0, (state.ticks - state.tick) * state.tick_seconds - elapsed);
    setClock(left, state.ticks * state.tick_seconds);
  }
  requestAnimationFrame(clockLoop);
}

// ------------------------------------------------------------- network

function connect() {
  const [ticks, speed] = $("length").value.split(",");
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const seed = new URLSearchParams(location.search).get("seed"); // replay a deal: /?seed=123
  const seedPart = seed && /^\d+$/.test(seed) ? `&seed=${seed}` : "";
  ws = new WebSocket(`${proto}://${location.host}/ws?ticks=${ticks}&speed=${speed}${seedPart}`);
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "state") render(msg);
    else if (msg.type === "reveal") showReveal(msg);
  };
  ws.onclose = () => {
    if (state && state.tick < state.ticks) toast("Disconnected from the table");
  };
}

function send(msg) {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
}

let toastTimer = 0;
function toast(text, ok = false) {
  const t = $("toast");
  t.textContent = text;
  t.className = `toast show ${ok ? "ok" : ""}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.className = "toast"), 2200);
}

// ---------------------------------------------------------- quick order

$("cmd").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("cmd-input");
  const text = input.value.trim().toLowerCase();
  const suitOf = (k) => SUITS.findIndex((s) => s.key === k);
  let m;
  if (text === "x") send({ action: "cancel_all" });
  else if ((m = text.match(/^(b|a|o)\s*([schd])\s*(\d+)$/))) {
    send({ action: m[1] === "b" ? "bid" : "offer", suit: suitOf(m[2]), price: Number(m[3]) });
  } else if ((m = text.match(/^(lift|l|buy)\s*([schd])$/))) send({ action: "buy", suit: suitOf(m[2]) });
  else if ((m = text.match(/^(hit|sell)\s*([schd])$/))) send({ action: "sell", suit: suitOf(m[2]) });
  else {
    toast("Try: b c 7 · a s 3 · lift h · hit d · x");
    return;
  }
  input.value = "";
});

document.addEventListener("keydown", (e) => {
  if (e.key === "/" && document.activeElement.tagName !== "INPUT") {
    e.preventDefault();
    $("cmd-input").focus();
  }
});

// --------------------------------------------------------------- reveal

function money(x) {
  const r = Math.round(x * 100) / 100;
  return `${r < 0 ? "−" : ""}$${Math.abs(r).toFixed(Number.isInteger(r) ? 0 : 2)}`;
}

function showReveal(r) {
  const goal = SUITS[r.goal];
  const long = SUITS[r.long];
  $("reveal-title").innerHTML = `<span class="${goal.red ? "suit-red" : ""}">${goal.sym}</span> <em>${goal.name}</em> was the goal.`;
  $("flips").innerHTML = r.counts
    .map((n, i) => {
      const s = SUITS[i];
      const tag = i === r.goal ? "goal" : i === r.long ? "the 12" : "";
      return `<div class="flip ${s.red ? "red" : "black"} ${i === r.goal ? "goal" : ""}"><div class="face"><div>
        <div class="g">${s.sym}</div><div class="n">${n} cards</div><div class="tag">${tag}</div></div></div></div>`;
    })
    .join("");

  const best = Math.max(...r.profit);
  $("payouts").innerHTML =
    `<tr><th>Player</th><th>${goal.sym} held</th><th>$10s</th><th>Bonus</th><th>Trading</th><th>Profit</th></tr>` +
    r.names
      .map(
        (n, p) => `<tr class="${p === 0 ? "you" : ""}" style="animation-delay:${0.8 + p * 0.1}s">
        <td>${n}${r.profit[p] === best ? " ★" : ""}</td><td>${r.goal_cards[p]}</td><td>${money(r.goal_payout[p])}</td>
        <td>${money(r.bonus[p])}</td><td>${money(r.trading_pnl[p])}</td>
        <td class="${r.profit[p] >= 0 ? "up" : "down"}">${r.profit[p] >= 0 ? "+" : ""}${money(r.profit[p])}</td></tr>`,
      )
      .join("");

  const agent = r.agents[0];
  if (agent) drawMind(r, agent, goal, long);
  $("seed").textContent = `deal #${r.seed}`;
  $("reveal").classList.remove("hidden");
  $("again").focus();
}

function drawMind(r, agent, goal, long) {
  const W = 640, H = 280, L = 40, R = 14, T = 12, B = 30;
  const x = (t) => L + (t / r.ticks) * (W - L - R);
  const y = (p) => T + (1 - p) * (H - T - B);
  const pts = agent.history;
  let svg = "";
  [0, 0.25, 0.5, 0.75, 1].forEach((p) => {
    svg += `<line class="axis" x1="${L}" x2="${W - R}" y1="${y(p)}" y2="${y(p)}" opacity="${p === 0 ? 1 : 0.5}"/>`;
    svg += `<text x="${L - 6}" y="${y(p) + 4}" text-anchor="end">${Math.round(p * 100)}%</text>`;
  });
  svg += `<text x="${L}" y="${H - 8}">deal</text><text x="${W - R}" y="${H - 8}" text-anchor="end">bell</text>`;
  SUITS.forEach((s, i) => {
    let d = `M${x(pts[0][0]).toFixed(1)},${y(pts[0][1][i]).toFixed(1)}`;
    for (let k = 1; k < pts.length; k++) {
      d += ` H${x(pts[k][0]).toFixed(1)} V${y(pts[k][1][i]).toFixed(1)}`;
    }
    svg += `<path class="line ${i === r.goal ? "goal" : ""}" d="${d}" stroke="var(--s${i})"/>`;
  });
  const chart = $("chart");
  chart.innerHTML = svg;
  chart.querySelectorAll(".line").forEach((p) => p.style.setProperty("--len", Math.ceil(p.getTotalLength())));

  $("legend").innerHTML = SUITS.map(
    (s, i) => `<span><i style="background:var(--s${i})"></i>${s.sym} ${s.name}${i === r.goal ? " (goal)" : ""}</span>`,
  ).join("");

  const seat = agent.seat;
  const dealt = r.dealt[seat];
  const first = pts[0][1];
  const last = pts[pts.length - 1][1];
  const pct = (p) => `${Math.round(p * 100)}%`;
  const firstTop = first.indexOf(Math.max(...first));
  const lastTop = last.indexOf(Math.max(...last));
  const handTxt = dealt.map((n, i) => `${SUITS[i].sym}${n}`).join(" ");
  let verdict;
  if (lastTop === r.goal && firstTop !== r.goal) verdict = `Watching the table changed its mind, and it was right.`;
  else if (lastTop === r.goal) verdict = `It had the right idea from its cards and grew more confident.`;
  else verdict = `It ended up favouring ${SUITS[lastTop].sym}. The table misled it this time.`;
  $("mind-sub").textContent = `Its chance that each suit is the goal, updated as it saw quotes and trades.`;
  $("mind-note").innerHTML =
    `Dealt <span class="mono">${handTxt}</span>, it first gave ${goal.sym} <b>${pct(first[r.goal])}</b>` +
    ` (its top pick was ${SUITS[firstTop].sym} at ${pct(first[firstTop])}). By the bell: ${goal.sym} <b>${pct(last[r.goal])}</b>. ${verdict}` +
    ` The 12-card suit was ${long.sym}, so ${goal.sym} was the goal.`;

  $("trust").innerHTML =
    `<h3>How much it trusted each player (P informed)</h3>` +
    r.names
      .map((n, p) =>
        p === seat
          ? ""
          : `<div class="trust-row"><span>${n}</span><div class="trust-bar"><div style="width:${(agent.p_informed[p] * 100).toFixed(0)}%"></div></div><span class="mono dim">${pct(agent.p_informed[p])}</span></div>`,
      )
      .join("");
}

// ---------------------------------------------------------------- start

$("start").addEventListener("click", () => {
  $("intro").classList.add("hidden");
  seenTrades = 0;
  connect();
});

$("again").addEventListener("click", () => {
  $("reveal").classList.add("hidden");
  $("tape").innerHTML = "";
  SUITS.forEach((_, i) => ($(`last${i}`).textContent = ""));
  seenTrades = 0;
  state = null;
  send({ action: "new_round" });
});

buildPit();
requestAnimationFrame(clockLoop);
$("start").focus();
