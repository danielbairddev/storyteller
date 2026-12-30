// Being in the village yourself: your own feet, eyes and voice. The world itself runs in sim/live.py.
let A, me = null, S = {}, M = null, rows = {}, have = {}, walk = null, wide = 0, clockAt = 0, polled = false, hour = 20, note = "", noteUntil = 0, seenGrid = null, spoil = false;
const cid = Math.random().toString(36).slice(2), pos = { x: 0, y: 0, dx: 0, dy: 1, dist: 0, moving: false, jump: -1 }, keys = new Set(), WALK = 2.6, RUN = 5.2;
let mind = null, touched = performance.now(), news = null, allMem = false, ideaAt = "";
let path = [], goal = null, said = "", folkKey = null, lastSay = "", typing = -1e9, drawn = "", heads = new Map(), overheard = [], shownChat = 0;
const post = async (what, d = {}) => { const r = await fetch("/live/" + what, { method: "POST", body: JSON.stringify({ cid, ...d }) }); return r.json(); };
const tell = (s, sec = 6) => { note = s; noteUntil = performance.now() + sec * 1000; };
const act = async (what, d) => { const r = await post(what, d); if (r.error) tell(r.error); return r; };
const free = (x, y) => { const i = Math.floor(y) * wide + Math.floor(x); return x > 0 && y > 0 && x < wide && walk && !!(walk[i >> 3] >> (i & 7) & 1); };
const own = () => !!S.me?.villager && !!mind && mind.id === me; // inside a villager, with their mind open
const name = id => id === me ? "You" : A.esc(M?.byId[id]?.name ?? "Someone");

// ---- your own pace: free, or tied to the village's clock -----------------------------------------------------
let tied = localStorage.getItem("tied") === "1", waiting = [], swung = -1;
const pulse = () => (S.rate || 0) * hour; // 1 when an hour of village time takes its usual twenty seconds
async function deed(what, d) { // when tied, nothing you do happens while time stands still, and a blow takes its time
  if (!tied) return act(what, d); if (what === "hit") { if (A.now() - swung < .05) return; swung = A.now(); }
  if (S.rate) return act(what, d); if (what === "hit" && waiting.some(w => w[0] === "hit")) return; waiting.push([what, d]); tell("You'll do that as soon as time moves again.", 4);
}
function pace(on) { tied = on; localStorage.setItem("tied", on ? "1" : "0"); const b = A.$("tied"); b.textContent = `My pace: ${on ? "village time" : "free"}`; b.setAttribute("aria-pressed", on); if (!on) for (const w of waiting.splice(0)) act(...w); }

// ---- keeping up with the world -------------------------------------------------------------------------
function takeRows(r) {
  for (const k of ["events.json", "minds.json", "lore.json"]) if (r[k]?.length) { rows[k] = (rows[k] || []).concat(r[k]).sort((a, b) => a.t - b.t); if (k === "events.json") A.events(rows[k]); else if (k === "minds.json") A.mind.load(rows[k]); else A.mind.setLore(rows[k]); }
  if (r.changes?.length) { const c = live.chunk, W = A.state(), done = W.c === c ? W.i : 0; c.changes = c.changes.slice(0, done).concat(c.changes.slice(done), r.changes).map((q, i) => [q, i]).sort((a, b) => a[1] < done && b[1] < done ? a[1] - b[1] : a[1] < done ? -1 : b[1] < done ? 1 : a[0][0] - b[0][0]).map(q => q[0]); }
}
function takeState(s) {
  S = s; const c = live.chunk, i = s.day - c.t0 / 24; c.days[i] = s.today; for (let d = 0; d < i; d++) c.days[d] ||= s.today;
  if (s.walk) { const b = atob(s.walk); walk = Uint8Array.from(b, q => q.charCodeAt(0)); S.walk = null; }
  if ("mind" in s) mind = s.mind; if (s.news && s.news !== news) tell(s.news, 12); news = s.news ?? null;
  if (s.manifest) { M = s.manifest; A.set(M); } if (s.seen) live.seen = s.seen;
  me = s.me?.id ?? null; live.me = me; if (me && live.ghost) ghost(false); if (s.me && s.me.jump !== pos.jump) { Object.assign(pos, { x: s.me.x, y: s.me.y, jump: s.me.jump, moving: false }); path = []; }
  live.led = !!s.plan?.on || !!s.bound?.led; if (!live.led && live.after) { const f = live.after; live.after = null; f(); } if (s.rate) for (const w of waiting.splice(0)) act(...w);
  if (s.chat && !s.chat.over) { if (shownChat !== s.chat.n) { shownChat = s.chat.n; A.$("say").value = ""; lastSay = ""; path = []; setTimeout(() => A.$("say").focus(), 30); } }
  for (const k of s.talks) for (const [i, l] of k.lines.entries()) { const id = `${k.n}.${i}`; if (!overheard.some(o => o.id === id)) overheard.push({ id, t: s.now, ...l }); }
}
async function poll() {
  if (polled || live.gone) return; polled = true;
  try {
    const s = await post("tick", { cid, have, x: +pos.x.toFixed(2), y: +pos.y.toFixed(2), moving: pos.moving, jump: pos.jump, tied, typing: performance.now() - typing < 8000, idle: Math.round((performance.now() - touched) / (live.ghost && !document.hidden ? 15000 : 1000)), mindver: S.mindver, walkver: S.walkver, mver: S.mver });
    if (s.elsewhere) { live.gone = true; S = { ...S, rate: 0, slow: null, busy: null }; polled = false; return dock(); } if (s.error) throw new Error(s.error); have = s.have; takeRows(s.rows);
    for (const [id, tail] of Object.entries(s.legs)) { const L = live.chunk.legs[id] ||= []; while (tail.length && L.length && L.at(-1)[0] >= tail[0][0] - .0005) L.pop(); L.push(...tail); }
    clockAt = performance.now(); takeState(s); live.lost = false;
  } catch (e) { live.lost = true; } finally { polled = false; }
  dock();
}

// ---- finding a way on foot -----------------------------------------------------------------------------
function route(x0, y0, x1, y1) {
  const a = Math.floor(y0) * wide + Math.floor(x0), b = Math.floor(y1) * wide + Math.floor(x1), from = new Map([[a, -1]]); let edge = [a], best = a, near = 1e9;
  for (let n = 0; edge.length && n < 260 && !from.has(b); n++) { const next = []; for (const q of edge) { const x = q % wide, y = q / wide | 0; for (const [i, j] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) { const r = (y + j) * wide + x + i; if (from.has(r) || !free(x + i + .5, y + j + .5) || i && j && !(free(x + i + .5, y + .5) && free(x + .5, y + j + .5))) continue; from.set(r, q); next.push(r); const d = Math.hypot(x + i - x1, y + j - y1); if (d < near) { near = d; best = r; } } } edge = next; }
  const out = []; for (let q = from.has(b) ? b : best; q !== a && q !== -1 && q !== undefined; q = from.get(q)) out.unshift([q % wide + .5, (q / wide | 0) + .6]); if (from.has(b) && out.length) out[out.length - 1] = [x1, y1]; return out;
}
let halting = 0; // taking back control takes a moment, and one request is enough
const halt = () => { if (performance.now() - halting > 1000) { halting = performance.now(); act("halt"); } };
function feet(dt) {
  if (live.led) { const a = A.at(me, A.now(), live.chunk); if (a) Object.assign(pos, { x: a.x, y: a.y, moving: a.act === "walk", dx: a.dx ?? pos.dx, dy: a.dy ?? pos.dy }); if (["w", "a", "s", "d", "arrowup", "arrowdown", "arrowleft", "arrowright"].some(k => keys.has(k)) && !S.bound) halt(); return; }
  if (S.bound && S.bound.how !== "jail") { path = []; goal = null; pos.moving = false; return; }
  if (tied) dt *= pulse(); for (let n = Math.max(1, Math.ceil(dt * RUN / .4)), i = 0; i < n; i++) stride(dt / n);
}
function stride(dt) {
  if (!me || live.gone || S.skip || S.state !== "open") { pos.moving = false; return; }
  let dx = (keys.has("d") || keys.has("arrowright") ? 1 : 0) - (keys.has("a") || keys.has("arrowleft") ? 1 : 0), dy = (keys.has("s") || keys.has("arrowdown") ? 1 : 0) - (keys.has("w") || keys.has("arrowup") ? 1 : 0), run = keys.has("shift");
  if (dx || dy) { path = []; goal = null; } else {
    if (goal) { const g = A.at(goal, A.now(), live.chunk); if (!g) goal = null; else if (Math.hypot(g.x - pos.x, g.y - pos.y) < 1.9) { const to = goal; goal = null; path = []; if (S.drive) address(to); else act("talk", { to }); } else if (!path.length || Math.hypot(g.x - path.at(-1)[0], g.y - path.at(-1)[1]) > 2) { path = route(pos.x, pos.y, g.x, g.y); if (!path.length) { goal = null; tell("You can't get there from here."); } } run = goal && Math.hypot(g?.x - pos.x, g?.y - pos.y) > 9; }
    while (path.length && Math.hypot(path[0][0] - pos.x, path[0][1] - pos.y) < .12) path.shift(); if (path.length) { dx = path[0][0] - pos.x; dy = path[0][1] - pos.y; }
  }
  const len = Math.hypot(dx, dy); if (!len || !dt) { pos.moving = false; return; }
  const step = Math.min((run ? RUN : WALK) * dt, path.length ? len : 9), mx = dx / len * step, my = dy / len * step, ox = pos.x, oy = pos.y;
  if (free(pos.x + mx, pos.y + my)) { pos.x += mx; pos.y += my; } else if (mx && free(pos.x + mx, pos.y)) pos.x += mx; else if (my && free(pos.x, pos.y + my)) pos.y += my; else path = [];
  const d = Math.hypot(pos.x - ox, pos.y - oy); pos.moving = d > .001; pos.dist += d; if (d > .001) { pos.dx = pos.x - ox; pos.dy = pos.y - oy; }
}

// ---- who is close by ----------------------------------------------------------------------------------
const folk = () => !me || !M || !A.state()?.day ? [] : M.people.filter(p => p.id !== me && A.isAlive(p, A.now())).map(p => { const a = A.at(p.id, A.now(), live.chunk); return a && { p, a, d: Math.hypot(a.x - pos.x, a.y - pos.y) }; }).filter(q => q && q.d < 14 && !live.unseen(A.state(), pos)(q.a)).sort((a, b) => a.d - b.d);
let shown = []; // the list keeps its rows while the mouse is over it, so nobody slips under the pointer
const still = () => { const all = folk(); if (shown.length && A.$("panel").matches(":hover")) return shown.map(id => all.find(q => q.p.id === id) || { p: M.byId[id], a: { act: "gone" }, d: 99 }); const l = all.slice(0, 12).sort((a, b) => a.p.name < b.p.name ? -1 : 1); shown = l.map(q => q.p.id); return l; };
const nearest = () => folk().find(q => q.d < 3.4 && A.isFolk(q.p) && q.a.act !== "sleep" && A.ageOf(q.p, A.now()) >= 4);

// ---- what you carry, and what you can do with it here ---------------------------------------------------------
let grip = [], near = []; // like the list of people, the buttons stay put while the mouse is over them
function toDo() { // work within reach. Walking off stops it
  if (S.plan?.on) return ""; if (!A.$("panel").matches(":hover") || !near.length) near = S.jobs || [];
  return near.length ? `<h3>What you can do here</h3><div class="hands">${near.map(([d, what, , label]) => `<button data-work="${d}" data-what="${A.esc(what)}">${A.esc(label)}</button>`).join("")}</div>` : "";
}
function pockets() { return (S.spirits ? `<p>${A.esc(S.spirits)}</p>` : "") + toDo() + pack(); }
function pack() {
  if (!S.carry) return ""; if (!A.$("panel").matches(":hover") || !grip.length) grip = S.hands || [];
  return `<h3>What you carry</h3><p>${A.esc(S.carry.replace(/^You carry (.)/, (_, c) => c.toUpperCase()))}</p><div class="hands">${grip.map(([d, what, to, label]) => `<button data-hand="${d}" data-what="${A.esc(what)}" data-to="${to || ""}">${A.esc(label)}</button>`).join("")}</div>`;
}

// ---- force: the same rules for you and for everybody else -------------------------------------------------------
const TIED = { held: "You can't walk or fight while they have hold of you.", tied: "You can't walk or fight. Each try loosens the ropes a little more.", jail: "Each try loosens the door a little more. Anybody can let you out.", down: "You'll be able to get up again in about half a minute." };
let forceKey = "";
function force() {
  const el = A.$("force"), b = S.bound, l = S.force || [], h = (b ? `<p><b>You are ${A.esc(b.text)}.</b> ${b.led ? "They are taking you to the jail." : TIED[b.how]}</p>` : "") + (l.length ? `<div class="hands">${l.map(([d, , to, label]) => `<button type="button" data-force="${d}" data-to="${to || ""}">${A.esc(label)}</button>`).join("")}</div>` : "");
  el.hidden = !h; if (h !== forceKey) { forceKey = h; el.innerHTML = h; }
}

// ---- the box with what is said --------------------------------------------------------------------------------
// It follows the newest line. Scroll up to read and it holds still, and a bubble counts what is new further down.
const lines = { reading: false, first: 0, last: 0, read: 0, from: [] };
const atEnd = el => el.scrollHeight - el.scrollTop - el.clientHeight < 24;
function bubble() {
  const el = A.$("chatlines"), b = A.$("more"); if (!el.clientHeight) return;
  lines.reading = !atEnd(el); if (!lines.reading) lines.read = lines.last; b.hidden = !lines.reading; if (!lines.reading) return;
  const fresh = lines.from.filter(n => n > lines.read).length, w = fresh ? `${fresh} new \u2193` : "Latest \u2193"; b.classList.toggle("go", !!fresh); if (b.textContent !== w) b.textContent = w;
}
function toEnd() { const el = A.$("chatlines"); el.scrollTop = el.scrollHeight; bubble(); }
function pour(l, line, rest) { // each line has a number, n, that only goes up
  const el = A.$("chatlines"), end = l.at(-1)?.n ?? lines.last, spoke = l.some(r => r.who === me && r.n > lines.last), stay = !!el.clientHeight && !atEnd(el) && !spoke && end >= lines.last;
  const top = el.scrollTop, held = stay && [...el.querySelectorAll("[data-n]")].find(p => p.offsetTop + p.offsetHeight > el.offsetTop + top), was = held ? held.offsetTop : 0;
  el.innerHTML = l.map(line).join("") + rest; Object.assign(lines, { first: l[0]?.n ?? 0, last: end, from: l.filter(r => r.who !== me).map(r => r.n) });
  if (!stay) return toEnd(); const same = held && el.querySelector(`[data-n="${held.dataset.n}"]`); el.scrollTop = top + (same ? same.offsetTop - was : 0); bubble();
}

// ---- telling your own character what to do -----------------------------------------------------------------------
let planKey = "", planOff = "", planEnd = 0;
function planned() {
  const p = S.plan, el = A.$("plan"), id = p && p.text + p.steps.length + p.note; if (p?.over && !planEnd) planEnd = performance.now(); if (!p?.over) planEnd = 0;
  el.hidden = !p || p.over && (planOff === id || performance.now() - planEnd > 25000); if (el.hidden) return; const key = JSON.stringify(p); if (key === planKey) return; planKey = key;
  const mark = { done: "\u2713", now: "\u25b8", failed: "\u2717", stopped: "\u2013", next: "\u00b7" };
  el.innerHTML = `<div class="chathead"><b>${A.esc(p.text)}</b><button type="button" data-plan="${p.over ? "close" : "stop"}">${p.over ? "Close" : "Stop"}</button></div>` + p.steps.map(q => `<p class="${q.state}"><span>${mark[q.state]}</span> ${A.esc(q.label)}${q.how && q.state === "failed" ? `<small>${A.esc(q.how)}</small>` : ""}</p>`).join("") + (p.asking ? `<p class="soft">Working out ${p.steps.length ? "what to do next" : "how to do that"}</p>` : p.note ? `<p class="soft">${A.esc(p.note)}</p>` : "");
  el.dataset.id = id;
}
const direct = () => !!S.drive && S.plan !== undefined; // what you write is what your character does, and /say speaks
const mayTalk = () => localStorage.getItem("mayspeak") !== "0";
const cleared = () => { A.$("say").value = ""; typing = -1e9; };
function order(v) { cleared(); A.$("say").blur(); path = []; goal = null; keys.clear(); act("plan", { text: v, quiet: !mayTalk() }); }
function utter(v, loud = "normal") { cleared(); deed("say", S.drive ? { text: v, to: A.$("sayto").value || null, loud } : { text: v }); }
function send(aloud) { // aloud: say it as it stands, instead of doing it
  const v = A.$("say").value.trim(); if (!S.drive) { if (v && !S.chat?.asking) utter(v); return; }
  if (v[0] === "/") { const [, how, rest] = v.match(/^\/(\S*)\s*(.*)$/s), w = how.toLowerCase(), loud = { say: "normal", shout: "shout", whisper: "quiet" }[w]; if (!loud) return tell(`Speak with /say, /shout or /whisper.${direct() ? " Anything else you write is what your character does." : ""}`); return rest ? utter(rest, loud) : tell(`Write what you want to ${w} after /${w}.`); }
  if (!v) { A.$("say").focus(); return direct() && tell(aloud ? "Write what you want to say first." : "Write what your character should do, such as: get food from the granary."); }
  return direct() && !aloud ? order(v) : utter(v);
}

// ---- speaking to anyone, when everybody decides for themselves ------------------------------------------------
function address(to) { const s = A.$("sayto"); fillTo(true, to); s.value = to || ""; if (s.value !== (to || "")) s.value = ""; if (direct() && !A.$("say").value.trim()) A.$("say").value = "/say "; A.$("say").focus(); }
function fillTo(force, plus) {
  const s = A.$("sayto"), l = folk().filter(q => q.d < 14 && A.isFolk(q.p) && A.ageOf(q.p, A.now()) >= 4).slice(0, 14), key = l.map(q => q.p.id).sort().join() + (plus || ""); if (!force && (key === folkKey || document.activeElement === s)) return; folkKey = key; const old = s.value, ids = [...new Set([...l.map(q => q.p.id), ...[plus || old].filter(Boolean)])];
  s.innerHTML = `<option value="">to everyone near</option>` + ids.map(i => `<option value="${i}">to ${A.esc(M.byId[i]?.name)}</option>`).join(""); s.value = ids.includes(old) ? old : "";
}
const target = () => folk().find(q => q.d < 2.3 && q.a.act !== "gone");
function voices() { // what has been heard, said and seen around you, and a box to speak that is always there
  const $ = A.$, on = !!me && S.state === "open" && !S.skip && !taking, box = $("chat"); box.hidden = !on; box.classList.add("open"); document.body.classList.toggle("beside", on); $("sayhow").hidden = false; $("trustbox").hidden = false; if (!on) { $("punch").hidden = true; $("force").hidden = true; $("hint").hidden = true; lines.reading = false; said = ""; $("plan").hidden = true; return; }
  fillTo(); const now = A.now(), l = lines.reading ? S.feed.filter(r => r.n >= lines.first) : S.feed.filter(r => now - r.t < 2.5).slice(-14), wait = S.deciding.map(name), h = S.hint, key = JSON.stringify([l.map(r => [r.n, now - r.t > .8]), wait, spoil, h?.asking]);
  if (key !== said) { said = key; pour(l, r => { const old = now - r.t > .8 ? " old" : ""; if (r.text) return `<p data-n="${r.n}" class="note${r.big ? " big" : ""}${old}">${A.esc(r.text)}</p>`; const how = `${r.loud === "shout" ? "shouting" : r.loud === "quiet" ? "whispering" : ""}${r.to && r.to !== me ? ` to ${name(r.to)}` : r.to ? " to you" : r.who === me ? " to everyone" : ""}`.trim(); return `<p data-n="${r.n}" class="${r.who === me ? "mine" : ""}${old}">${spoil && r.thought ? `<i>Thinks: ${A.esc(r.thought)}</i>` : ""}<b>${name(r.who)}</b>${how ? ` <span class="soft">${how}</span>` : ""}<b>:</b> ${A.esc(r.say)}${r.in ? ` <span class="soft">(in ${A.esc(M.tongues[r.in])})</span>` : ""}</p>`; }, wait.length ? `<p class="soft">${wait.slice(0, 5).join(", ")}${wait.length > 5 ? ` and ${wait.length - 5} more` : ""} ${wait.length > 1 ? "are" : "is"} deciding what to do</p>` : ""); }
  force(); planned(); const sug = $("suggest"); sug.hidden = !own(); sug.disabled = !!h?.asking; { const w = h?.asking ? "Thinking" : `What would ${M.byId[me].name} say?`; if (sug.textContent !== w) sug.textContent = w; }
  if (h?.say) { const id = h.n + h.say; if (id !== ideaAt) { ideaAt = id; address(h.to); $("say").value = (direct() ? "/say " : "") + h.say; typing = performance.now(); } }
  const n = nearest(), t = target(); live.near = n?.p.id ?? null; $("hint").hidden = true; const p = $("punch"); p.hidden = !t || !!S.bound; if (t) { const w = `Hit ${t.p.name} (F)`; if (p.textContent !== w) p.textContent = w; p.dataset.to = t.p.id; }
  const ph = direct() ? "What do you do? /say to speak" : n ? "Say something, or start with /shout or /whisper" : "Nobody is right beside you. /shout to be heard far away"; if ($("say").placeholder !== ph) $("say").placeholder = ph; A.panel(false);
}

// ---- taking someone over -------------------------------------------------------------------------------
let taking = false;
function openTake(on) {
  taking = on; if (on) A.$("takelist").innerHTML = M.people.filter(p => A.isAlive(p, A.now()) && p.id !== me && A.isFolk(p) && A.ageOf(p, A.now()) >= 4).sort((a, b) => a.name < b.name ? -1 : 1).map(p => `<button class="who" data-be="${p.id}"><span>${A.esc(p.name)}</span><span>${A.ageOf(p, A.now())}, ${A.esc(A.jobOf(p, A.now()))}</span></button>`).join(""); dock();
}
async function become(to) { openTake(false); goal = null; path = []; allMem = false; const r = await act("possess", { to }); if (!r.error) { document.activeElement?.blur(); tell(`You are ${M.byId[to].name} now. Walk and talk as usual.`, 10); } }
function inside(p, f, house, who) {
  const q = mind, t = q.think, cap = s => s[0].toUpperCase() + s.slice(1), mem = allMem ? q.mem : q.mem.slice(0, 10), row = (k, v) => v ? `<p><b>${k}</b> ${A.esc(v)}</p>` : "";
  return `<h2>${A.esc(p.name)}</h2><p class="soft">${A.ageOf(p, A.now())}, ${p.race}, ${A.esc(A.jobOf(p, A.now()))}. ${house.length ? `Lives with ${A.esc(house.slice(0, 4).join(", "))}.` : "Lives alone."} Feels ${A.esc(q.body)}.</p>` +
    `<h3>On their mind</h3><div class="mindnow"><p>${t?.text ? A.esc(t.text) : t?.asking ? "Listening in" : "Nothing yet."}</p><button data-think ${t?.asking ? "disabled" : ""}>${t?.asking ? "Thinking" : "Ask again"}</button>${t?.text ? `<small>${A.clock(t.t < 0 ? A.now() : t.t)}</small>` : ""}</div>` + pockets() +
    (q.goals?.length ? `<h3>Goals</h3>${q.goals.map(g => `<p>${A.esc(g)}</p>`).join("")}` : "") + (q.digest ? `<h3>What has happened to them</h3>${q.digest.story.map(w => `<p>${A.esc(w)}</p>`).join("")}<h3>What they have learned</h3>${q.digest.learned.map(w => `<p>${A.esc(w)}</p>`).join("")}` : "") + row("Next step", q.plan) + row("Wants", q.want) + row("Fears", q.fear) + row("Hides", q.secret) + row("Is", q.nature) +
    `<h3>Close by</h3>${f.map(c => `<button class="who" data-walk="${c.p.id}"><span>${A.esc(c.p.name)}</span><span>${c.a.act === "gone" ? "out of sight" : c.a.act === "sleep" ? "asleep" : c.d < 3.4 ? "talk" : `${Math.round(c.d)} m, walk over`}</span></button>`).join("") || `<p class="soft">Nobody in sight.</p>`}` +
    (q.bonds.length ? `<h3>How they feel about people</h3>` + q.bonds.map(([, n, feel, why]) => `<div class="mem">${A.esc(cap(feel))} <b>${A.esc(n)}</b>${why ? `<small>${A.esc(why)}</small>` : ""}</div>`).join("") : "") +
    (q.lost?.length ? `<h3>People they have lost</h3>${q.lost.map(w => `<p>${A.esc(w)}</p>`).join("")}` : "") +
    (q.mem.length ? `<h3>What they remember</h3>` + mem.map(([when, text, src, w]) => `<div class="mem w${w}"><small>${A.esc(cap(when))}${src ? `, from ${A.esc(src)}` : ""}</small>${A.esc(text)}</div>`).join("") + (q.mem.length > 10 ? `<button data-mem>${allMem ? "Show fewer" : `Show all ${q.mem.length}`}</button>` : "") : "") +
    (q.story ? `<h3>Their life so far</h3><p>${A.esc(q.story)}</p>` : "");
}

// ---- the parts of the page that belong to playing ---------------------------------------------------------
function dock() {
  const $ = A.$, c = S.chat, open = c && !c.over, dark = A.now() % 24 >= 18 || A.now() % 24 < 5; $("playbar").hidden = false; $("join").hidden = !!me || live.ghost || S.state !== "open" || taking; $("ghost").hidden = live.ghost; $("take").hidden = !taking || S.state !== "open"; $("possess").hidden = S.mindver === undefined; $("possess").disabled = S.skip || S.state !== "open"; $("possess").textContent = S.me?.villager ? `Let go of ${M.byId[me]?.name}` : "Take over"; $("orbe").hidden = S.mindver === undefined; $("chat").hidden = !open || !me;
  $("sleep").hidden = !!S.drive; $("sleep").disabled = !me || !dark || S.skip; $("leave").disabled = !live.ghost && (!me || S.me?.villager || S.state !== "open"); { const w = live.ghost ? "Stop watching" : "Leave the village"; if ($("leave").textContent !== w) $("leave").textContent = w; } { const old = me || !M ? [] : M.people.filter(p => p.player && p.left != null && p.died == null), h = old.map(p => `<button type="button" class="go" data-back="${p.id}">Come back as ${A.esc(p.name)}</button>`).join(""); if ($("again").dataset.h !== h) { $("again").innerHTML = h; $("again").dataset.h = h; } } for (const b of $("pspeed").children) b.setAttribute("aria-pressed", +b.dataset.speed === S.speed);
  const q = S.pulse; $("pbusy").textContent = q ? `${q.thinking} of ${q.of} thinking${q.sec ? `, about ${q.sec} s each` : ""}` : S.busy ? `Qwen: ${S.busy.what}, ${S.busy.sec} s` : "";
  const ready = !S.skip; $("join").querySelector("button").disabled = !ready; $("joinwhere").textContent = ready ? `${A.dateOf(A.now())}. ${M.origin ? `Time stands still while nobody is here.` : ""}` : "The village is waking up.";
  $("pnote").textContent = live.gone ? "You opened the village in another tab. Reload this one to play here instead." : live.lost ? "Lost touch with the village. Is sim/live.py still running?" : S.state === "broken" ? "Something went wrong in the village. See recordings/.live.log." : S.state === "leaving" ? "This world is closing. The village lives out the rest of the day so the recording ends cleanly, which can take a few minutes. You can rejoin it later." : S.state === "done" ? "" : S.waiting ? "Waiting for Qwen to come back" : performance.now() < noteUntil ? note : S.skip && me ? "You're asleep" : "";
  const slow = S.slow, words = slow ? `${slow.to === 0 ? "Time is stopped" : `Time at ${slow.to < .2 ? "1/8" : slow.to < .3 ? "1/4" : slow.to < .45 ? "1/3" : slow.to < .7 ? "1/2" : "3/4"} speed`}: ${slow.why}` : ""; $("pace").hidden = !words; if ($("pace").textContent !== words) $("pace").textContent = words;
  if (S.state === "done" && !live.over) { live.over = true; $("pnote").innerHTML = `Your visit is recorded. <a style="color:var(--accent)" href="http://localhost:8420/?run=${encodeURIComponent(M.name)}">Watch it back</a>`; }
  if (live.over) $("pnote").innerHTML ||= `<a href="http://localhost:8420/?run=${encodeURIComponent(M.name)}">Watch it back</a>`;
  if (S.drive) return voices();
  if (open) {
    const other = c.who.find(i => i !== me), key = JSON.stringify([c, spoil]); $("chatwho").textContent = M.byId[other]?.name ?? "";
    if (key !== drawn) { drawn = key; pour(c.lines.map((l, i) => ({ ...l, n: c.n * 1000 + i })), l => `<p data-n="${l.n}" class="${l.who === me ? "mine" : ""}">${spoil && l.thought ? `<i>Thinks: ${A.esc(l.thought)}</i>` : ""}<b>${name(l.who)}:</b> ${A.esc(l.say)}${l.in ? ` <span class="soft">(in ${A.esc(M.tongues[l.in])})</span>` : ""}</p>`, (c.idea && c.idea.n === c.lines.length ? `<i>${A.esc(M.byId[me].name)} thinks: ${A.esc(c.idea.thought)}</i>` : "") + (c.asking ? `<p class="soft">${name(c.asking)} is thinking</p>` : c.note ? `<p class="soft">${A.esc(c.note)}</p>` : c.lines.length ? "" : `<p class="soft">${name(other)} stops and looks at you.</p>`)); }
    $("sayform").querySelector("button.go").disabled = !!c.asking; const sug = $("suggest"); sug.hidden = !own(); sug.disabled = !!c.asking || c.musing; { const w = c.musing ? "Thinking" : `What would ${M.byId[me].name} say?`; if (sug.textContent !== w) sug.textContent = w; }
    if (c.idea && c.idea.n === c.lines.length) { const id = `${c.n}.${c.idea.n}.${c.idea.say}`; if (id !== ideaAt) { ideaAt = id; $("say").value = c.idea.say; typing = performance.now(); $("say").focus(); } }
  } else if (c && c.over && c.note && lastSay !== c.n + c.note) { lastSay = c.n + c.note; tell(c.note, 7); }
  const n = me && !open && S.state === "open" && !S.skip ? nearest() : null; $("hint").hidden = !n; if (n) { const s = `<kbd>E</kbd> Talk to ${A.esc(n.p.name)}`; if ($("hint").innerHTML !== s) $("hint").innerHTML = s; } live.near = n?.p.id ?? null; A.panel(false);
}

// ---- watching without being there ---------------------------------------------------------------------------
// No character is made and the village is told nothing, so nobody can see or hear whoever watches. Only the camera moves.
const reveal = on => { spoil = on; A.all(on); document.body.classList.toggle("spoil", on); A.$("spoil").textContent = `Secrets: ${on ? "shown" : "hidden"}`; if (!on) document.querySelector("[data-tab]").click(); A.panel(true); };
function ghost(on) {
  if (live.ghost === on) return; live.ghost = on; document.body.classList.toggle("ghost", on); keys.clear(); path = []; goal = null; A.free(); reveal(on); if (on) { taking = false; document.activeElement?.blur(); tell("Fly with WASD or drag", 8); }
  document.querySelector("[data-tab=me]").textContent = on ? "Everybody" : "You";
  const u = new URL(location.href); if (on) u.searchParams.set("watch", "1"); else u.searchParams.delete("watch"); history.replaceState(null, "", u); dock();
}
function fly(dt) { // faster from high up, so that crossing the map takes about as long at any zoom
  const on = (...k) => k.some(q => keys.has(q)) ? 1 : 0, dx = on("d", "arrowright") - on("a", "arrowleft"), dy = on("s", "arrowdown") - on("w", "arrowup"), len = Math.hypot(dx, dy); if (!len) return;
  const c = A.cam, v = 520 / c.z * (keys.has("shift") ? 2.6 : 1) * dt / len; A.free(); c.x = Math.max(0, Math.min(wide, c.x + dx * v)); c.y = Math.max(0, Math.min(A.tall(), c.y + dy * v));
}
const spoken = () => A.mind.acts.filter(r => r.do === "say" && r.args?.what && r.t <= A.now() && A.now() - r.t < .035 + r.args.what.length * .0005); // without a body there is no list of what was heard, so it comes from what they chose to say
function abroad() { // where everybody is, for whoever watches
  const all = M.people.filter(p => A.isAlive(p, A.now())).map(p => ({ p, a: A.at(p.id, A.now(), live.chunk) })).filter(q => q.a && q.a.act !== "gone").sort((a, b) => A.isFolk(b.p) - A.isFolk(a.p) || (a.p.name < b.p.name ? -1 : 1));
  return `<h2>Watching</h2><p class="soft">You aren't there, and nobody can see you. Click somebody to follow them.</p><h3>Everybody (${all.length})</h3>${all.map(q => `<button class="who" data-p="${q.p.id}"><span>${A.esc(q.p.name)}</span><span>${A.esc(q.a.why || (q.a.act === "walk" ? "walking" : ""))}</span></button>`).join("")}<h3>Controls</h3><p><kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd>, arrows or dragging to fly, <kbd>Shift</kbd> to go faster, scroll to zoom</p><p><kbd>Esc</kbd> stop following</p>`;
}

const live = {
  ghost: false, me: null, chunk: null, seen: null, speaking: null, near: null, lost: false, over: false,
  async start(api) {
    A = api; const h = await post("hello", { cid }), $ = A.$; M = h.manifest; hour = h.hour; wide = h.map.w; live.chunk = { ...h.base, changes: h.changes, days: h.days, legs: h.legs };
    have = h.have; M.fields ||= h.map.fields; A.set(M); takeRows(h.rows); takeState({ ...h, walkver: undefined, mver: undefined }); clockAt = performance.now(); live.now = h.now; document.title = "In the village";
    const tabs = [...document.querySelectorAll("[data-tab]")]; tabs[0].hidden = false; tabs.forEach(q => q.setAttribute("aria-selected", q === tabs[0]));
    $("join").onsubmit = async e => { e.preventDefault(); const r = await post("join", { name: $("joinname").value, sex: $("joinsex").value, race: $("joinrace").value, age: $("joinage").value, trusted: S.drive && !!$("jointrust").value, standing: S.drive ? $("jointrust").value : "" }); $("joinsay").textContent = r.error || ""; if (!r.error) { document.activeElement?.blur(); tell("Walk with WASD, the arrow keys, or by clicking. Hold Shift to run.", 14); } };
    $("possess").onclick = () => { if (S.me?.villager) act("release"); else openTake(!taking); }; $("orbe").onclick = () => openTake(true); $("takeclose").onclick = () => openTake(false); $("suggest").onclick = () => act("suggest");
    $("takelist").onclick = e => { const b = e.target.closest("[data-be]"); if (b) become(b.dataset.be); };
    for (const k of ["pointermove", "pointerdown", "keydown", "wheel"]) addEventListener(k, () => { touched = performance.now(); }, { passive: true, capture: true });
    $("chatlines").onscroll = bubble; $("more").onclick = () => { $("more").blur(); toEnd(); };
    $("sayform").onsubmit = e => { e.preventDefault(); send(false); }; $("force").onclick = e => { const b = e.target.closest("[data-force]"); if (b) { b.blur(); deed("force", { do: b.dataset.force, to: b.dataset.to }); } }; $("punch").onclick = () => deed("hit", { to: $("punch").dataset.to }); $("say").oninput = () => typing = performance.now();
    $("aloud").hidden = $("chatty").hidden = !direct(); $("send").textContent = direct() ? "Do it" : "Say"; $("mayspeak").checked = mayTalk(); $("mayspeak").onchange = e => { localStorage.setItem("mayspeak", e.target.checked ? "1" : "0"); e.target.blur(); }; if (S.plan === undefined) $("jointrust").querySelector("[value=god]").remove(); $("aloud").onclick = () => send(true); $("say").onkeydown = e => { if (S.drive && e.key === "Enter" && e.shiftKey) { e.preventDefault(); send(true); } };
    $("plan").onclick = e => { const k = e.target.dataset.plan; if (k === "stop") act("halt"); else if (k) { planOff = $("plan").dataset.id; $("plan").hidden = true; } }; $("tied").onclick = () => { $("tied").blur(); pace(!tied); }; pace(tied);
    $("bye").onclick = () => { act("bye"); $("say").blur(); }; $("sleep").onclick = () => act("sleep"); $("pspeed").onclick = e => e.target.dataset.speed && act("speed", { speed: +e.target.dataset.speed });
    $("myeyes").onclick = () => { $("myeyes").textContent = `Only what I see: ${A.eyes(!A.eyes()) ? "on" : "off"}`; }; $("spoil").onclick = () => reveal(!spoil); $("ghost").onclick = () => ghost(true); if (!me && new URLSearchParams(location.search).has("watch")) setTimeout(() => ghost(true));
    $("fresh").onclick = e => { const b = e.currentTarget; if (b.dataset.sure) return location.assign(`http://localhost:8420/#fresh${M.floor ? "-floor" : ""}`); b.dataset.sure = 1; b.textContent = "Really start again?"; setTimeout(() => { delete b.dataset.sure; b.textContent = again; }, 4000); }; const again = M.floor ? "Start this floor again" : "Fresh village"; $("fresh").textContent = again; if (M.floor) { $("fresh").title = "Start again on the first morning. This world stays among the recordings"; document.querySelector("#join h1, h1").textContent = "Walk onto the first floor"; }
    $("leave").onclick = () => { if (live.ghost) return ghost(false); act("leave"); tell("You walked out. The village carries on, and you can come back whenever you like.", 12); };
    $("again").onclick = async e => { const b = e.target.closest("[data-back]"); if (b) { await act("join", { back: b.dataset.back }); document.activeElement?.blur(); } };
    $("recs").hidden = false; $("recs").onclick = () => { location.href = `http://localhost:8420/?run=${encodeURIComponent(M.name)}`; };
    addEventListener("keydown", e => { if (e.key === "Escape" && taking) return openTake(false); if (e.key === "Escape" && live.ghost) return A.free(true); if (e.key === "Escape" && S.chat && !S.chat.over) { act("bye"); $("say").blur(); return; } if (e.key === "Escape" && S.drive) { if (/^\/\w*\s*$/.test($("say").value)) $("say").value = ""; $("say").blur(); typing = -1e9; return; } if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return; const k = e.key.toLowerCase(); if (k.startsWith("arrow") || k === " ") e.preventDefault(); if (live.ghost) keys.add(k); else if (S.drive && (k === "enter" || k === "t")) { e.preventDefault(); if (k === "enter" && direct()) $("say").focus(); else address(null); } else if (S.drive && k === "f" && !e.repeat && !$("punch").hidden) deed("hit", { to: $("punch").dataset.to }); else if (k === "e" && live.near) { e.preventDefault(); if (S.drive) address(live.near); else act("talk", { to: live.near }); } else keys.add(k); });
    addEventListener("keyup", e => { keys.delete(e.key.toLowerCase()); }); addEventListener("blur", () => keys.clear()); setInterval(poll, 130); return h;
  },
  step(dt, t) { // time as the world tells it, smoothed between messages
    if (live.ghost) fly(dt); else feet(dt); const target = S.now + (S.rate || 0) * Math.min(.6, (performance.now() - clockAt) / 1000), off = target - t; return Math.abs(off) > .4 ? target : t + (S.rate || 0) * dt + off * Math.min(1, dt * 3);
  },
  led: false, after: null,
  where() { const a = live.led && A.at(me, A.now(), live.chunk); if (a) return a; const asleep = S.skip && me, talk = S.chat && !S.chat.over; return { x: pos.x, y: pos.y, act: asleep ? "sleep" : pos.moving ? "walk" : talk ? "talk" : "stand", dx: pos.dx, dy: pos.dy, dist: pos.dist, why: asleep ? "Asleep" : "", leg: 0, L: live.chunk.legs[me] || [] }; },
  unseen(s, a) { if (!A.eyes() || !me) return () => false; const v = A.view(s); return q => !v[Math.floor(q.y) * wide + Math.floor(q.x)] && Math.hypot(q.x - pos.x, q.y - pos.y) > 1.5; },
  close(id) { return id === live.near || S.chat && !S.chat.over && S.chat.who.includes(id) && id !== me || S.talks?.some(k => k.who.includes(id)); },
  facing(id, a, at) { if (a.act !== "talk") return null; const k = [S.chat && !S.chat.over ? S.chat : null, ...(S.talks || [])].find(k => k?.who.includes(id)), q = k && at(k.who.find(i => i !== id)); return q ? q.x < a.x : null; },
  tap(id, x, y) { if (live.ghost) return id ? A.follow(id) : A.free(true); if (!me || S.skip) return; if (S.chat && !S.chat.over) return; if (live.led) { live.after = () => live.tap(id, x, y); return halt(); } if (id && id !== me) { const p = M.byId[id], a = A.at(id, A.now(), live.chunk); if (a?.act === "sleep") return tell(`${p.name} is asleep.`); goal = id; path = []; } else { goal = null; path = route(pos.x, pos.y, x, y); } },
  bubbles(s) {
    const want = new Map(), on = [...(S.talks || [])]; live.speaking = null;
    for (const k of on) { const l = k.lines.at(-1); if (l) want.set(l.who, `<b>${name(l.who)}</b>${spoil && l.thought ? `<i>${A.esc(l.thought)}</i>` : ""}${A.esc(l.say)}`); if (k.asking && k.asking !== l?.who) want.set(k.asking, "…"); }
    if (S.drive) { const t = A.now(); for (const r of S.feed) if (r.say && r.who !== me && t - r.t < .035 + r.say.length * .0005) want.set(r.who, `<b>${name(r.who)}</b>${spoil && r.thought ? `<i>${A.esc(r.thought)}</i>` : ""}${A.esc(r.say)}`); for (const i of S.deciding) if (!want.has(i)) want.set(i, "…"); }
    if (live.ghost) for (const r of spoken()) want.set(r.who, `<b>${name(r.who)}</b>${spoil && r.thought ? `<i>${A.esc(r.thought)}</i>` : ""}${A.esc(r.args.what)}`);
    const c = S.chat; if (c && !c.over && c.asking) want.set(c.asking, "…"); live.speaking = [...want.keys()][0] ?? null;
    for (const [id, el] of heads) if (!want.has(id)) { el.remove(); heads.delete(id); }
    const [W, H] = A.size(); for (const [id, html] of want) { const a = A.at(id, A.now(), live.chunk); if (!a) continue; let el = heads.get(id); if (!el) { el = document.createElement("div"); A.$("heads").append(el); heads.set(id, el); } if (el.dataset.h !== html) { el.innerHTML = html; el.dataset.h = html; } const [x, y] = A.screen(a.x, a.y - 1.75), w = el.offsetWidth, h = el.offsetHeight, X = Math.max(8, Math.min(W - w - 8, x - w / 2)); el.hidden = x < 0 || x > W || y < 0 || y > H + 60; el.style.transform = `translate(${X | 0}px,${Math.max(56, y - h - 8) | 0}px)`; el.style.setProperty("--tip", Math.max(14, Math.min(w - 14, x - X)) + "px"); }
  },
  ask: mark => post("ask", { mark }),
  key() { return [me, S.state, S.mindver, allMem, Math.floor(performance.now() / 900), overheard.length].join(); },
  click(b) { if (live.ghost) return false; if (b.dataset.work) { path = []; goal = null; keys.clear(); near = []; act("work", { do: b.dataset.work, what: b.dataset.what }); return true; } if (b.dataset.hand) { deed("hand", { do: b.dataset.hand, what: b.dataset.what, to: b.dataset.to || null }).then?.(() => { grip = []; A.panel(true); }); return true; } if ("think" in b.dataset) { act("think"); return true; } if ("mem" in b.dataset) { allMem = !allMem; A.panel(true); return true; } if (b.dataset.walk) { live.tap(b.dataset.walk); return true; } if (b.dataset.p || b.dataset.k || b.dataset.t || "follow" in b.dataset || "eyes" in b.dataset) { if (b.dataset.p) A.select(b.dataset.p); return true; } return false; },
  html() {
    if (live.ghost) return abroad();
    if (!me || !M.byId[me]) return `<h2>${S.state === "open" ? "Not in the village yet" : "Closing"}</h2><p class="soft">${S.state === "open" ? "Choose a name and walk in." : "The world carries on without you."}</p>`;
    const p = M.byId[me], m = A.mind.mindAt(me, 1e9), f = still(), house = M.people.filter(q => q.home === p.home && q.id !== me && A.isAlive(q, A.now())).map(q => q.name), told = m.mem.filter(r => r.src || / showed | overheard |talked with/.test(r.text)).slice(-14).reverse(), places = Object.entries(m.places), who = id => name(id);
    if (own()) return inside(p, f, house, who);
    return `<h2>${A.esc(p.name)}</h2><p class="soft">${A.ageOf(p, A.now())}, ${p.role === "god" ? "a god in human form" : `${p.race}, a traveller`}. ${house.length ? `You have a bed with ${A.esc(house.slice(0, 3).join(", "))}.` : ""}</p>${pockets()}` +
      `<h3>Close by</h3>${f.map(q => `<button class="who" data-walk="${q.p.id}"><span>${A.esc(q.p.name)}</span><span>${q.a.act === "gone" ? "out of sight" : q.a.act === "sleep" ? "asleep" : q.d < 3.4 ? "talk" : `${Math.round(q.d)} m, walk over`}</span></button>`).join("") || `<p class="soft">Nobody in sight.</p>`}` +
      (overheard.length && !S.drive ? `<h3>You heard</h3>` + overheard.slice(-10).reverse().map(l => `<div class="mem"><small>${A.clock(l.t)}</small><b>${who(l.who)}:</b> ${A.esc(l.say)}</div>`).join("") : "") +
      (told.length ? `<h3>What you know</h3>` + told.map(r => `<div class="mem"><small>${r.src ? `From ${who(r.src)}` : A.dateOf(r.t)}</small>${A.esc(r.text)}</div>`).join("") : "") +
      (places.length ? `<h3>Places you know</h3>` + places.map(([k, q]) => `<div class="mem">${A.esc(k[0].toUpperCase() + k.slice(1))}${q.by ? ` <span class="soft">heard from ${who(q.by)}</span>` : ""}</div>`).join("") : "") +
      `<h3>Controls</h3><p><kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> or arrows to walk, <kbd>Shift</kbd> to run</p><p>Click the ground to go there, or someone to talk to them</p>${S.drive ? "<p><kbd>Enter</kbd> write what your character should do, such as <i>get food from the granary</i>. They work out how. Walk anywhere to take over again</p><p><b>/say</b>, <b>/shout</b> or <b>/whisper</b> and your words to speak, or <kbd>T</kbd>. <kbd>E</kbd> speak to whoever is closest, <kbd>F</kbd> hit whoever is right beside you, <kbd>Esc</kbd> stop writing</p>" : "<p><kbd>E</kbd> talk, <kbd>Esc</kbd> goodbye, scroll to zoom</p>"}`;
  },
};
export default live;
