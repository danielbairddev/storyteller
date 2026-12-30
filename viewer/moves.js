// What bodies are doing: who strikes, holds, ties or tends whom, who is down, hurt or bound, and which picture that needs.
import * as mind from "/viewer/mind.js";

const STRIKE = .035, FLINCH = .06, LINGER = 12; // in village hours: a blow landing, the jolt after it, and how long the dead stay where they fell, in recordings that say nothing more about them
export { LINGER };

// ---- how somebody is, moment by moment ------------------------------------------------------------------------
// New recordings say so in "body" rows. For older ones it is pieced together from the chronicle and from what came of each action.
const GUESS = [["badly hurt", 24], ["hurt", 45], ["a bit weak", 68], ["bruised", 84]];
let rows = new Map(), drops = [], known = false, from = [];
function gather(M, events) {
  if (from[0] === mind.bodies && from[1] === events && from[2] === mind.did && from[3] === M.people.length) return; from = [mind.bodies, events, mind.did, M.people.length]; rows = new Map(); drops = []; known = mind.bodies.length > 0;
  const add = (t, who, d) => { if (!who) return; const l = rows.get(who) || rows.set(who, []).get(who), was = l.at(-1) || { hp: 100, state: "", bleed: false, bound: false }, r = { hp: was.hp, state: was.state, bleed: was.bleed, ...d, t, who }; r.bound = !r.bleed && r.hp < 80 && (was.bound || was.bleed); l.push(r); if (r.hp < was.hp) { r.lost = was.hp - r.hp; drops.push(r); } };
  if (known) for (const r of mind.bodies) add(r.t, r.who, { hp: r.hp, state: r.state || "", bleed: !!r.bleed });
  else {
    const ids = new Map(M.people.map(p => [p.name, p.id])), all = [];
    for (const e of events) {
      const [p, q] = e.who || [], x = e.text; let m; if (!p) continue;
      if (/ ties up /.test(x)) all.push([e.t, q, { state: "tied" }]); else if (/ locks .* in the jail/.test(x)) all.push([e.t, q, { state: "jail" }]); else if (/ unties | lets .* out of the jail/.test(x)) all.push([e.t, q, { state: "" }]); else if (/gets out of the ropes|breaks out of the jail/.test(x)) all.push([e.t, p, { state: "" }]);
      else if (m = / (hits|wounds|shoots) /.exec(x)) all.push([e.t, q, m[1] === "hits" ? { least: 84 } : { least: 60, bleed: true }]);
    }
    for (const r of mind.did.values()) {
      const x = r.text || "", b = /^You bound (your own|(.+?)'s) wounds/.exec(x); if (b) { all.push([r.t, b[2] ? ids.get(b[2]) : r.who, { bleed: false }]); continue; }
      if (/^You (hit|struck|wounded|shot|stood)/.test(x)) for (const [n, id] of ids) { const m = new RegExp(`${n.replace(/[^\w ]/g, ".")} (?:is|looks) (badly hurt|hurt|a bit weak|bruised)`).exec(x); if (m) all.push([r.t, id, { hp: GUESS.find(g => g[0] === m[1])[1], ...(/bleeding/.test(x) && { bleed: true }) }]); }
    }
    for (const [t, who, { least, ...d }] of all.sort((a, b) => a[0] - b[0])) add(t, who, least ? { ...d, hp: Math.min(least, rows.get(who)?.at(-1)?.hp ?? 100) } : d);
  }
}
const WELL = { hp: 100, state: "", bleed: false, bound: false };
export function bodyOf(id, t) { const l = rows.get(id); if (!l || l[0].t > t) return WELL; let a = 0, b = l.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (l[m].t <= t) a = m; else b = m - 1; } return l[a]; }
export const level = b => b.hp < 30 ? 3 : b.hp < 55 ? 2 : b.hp < 75 || b.hp < 90 && !known ? 1 : 0;
// Where blood fell in the last hours. Only from wounds that bled, or from a bad beating.
export function spilled(t, far = 6) { const o = []; for (let i = drops.length - 1; i >= 0; i--) { const r = drops[i]; if (r.t > t) continue; if (r.t < t - far) break; if (r.bleed || r.hp < 40) o.push(r); } return o; }

// ---- who is doing what to whom, worked out once for every picture ------------------------------------------------
const AIMS = /^(Fighting with|Grabbing|Taking things from|Holding|Trying to tie up|Tying up|Standing over|Struggling with|Facing|Snarling at|Aiming at|Binding|Giving something to|Talking with|Shouting to|Teaching|With|Setting) (.+?)(?:'s wounds| free)?$/;
const parsed = new Map(), aimOf = why => { let r = parsed.get(why); if (r === undefined) { const m = AIMS.exec(why); parsed.set(why, r = m ? [m[1], m[2]] : null); if (parsed.size > 3000) parsed.clear(); } return r; };
let now = { t: -1 };
export function look(M, events, t, at) { // at(p): where somebody is, or null
  gather(M, events); const ats = new Map(), names = new Map(), hits = new Map(), hold = new Map(), near = new Map();
  for (const p of M.people) { const a = at(p); if (a) { ats.set(p.id, a); names.set(p.name, p.id); } }
  for (const [id, a] of ats) {
    const L = a.L, i = a.leg, g = L?.[i], aim = g && g[2] !== "walk" && aimOf(g[4] || ""), to = aim && names.get(aim[1]); if (to && to !== id) { a.verb = aim[0]; a.to = to; if (/^(Holding|T)/.test(aim[0]) && aim[0] !== "Teaching" && aim[0] !== "Talking with") hold.set(to, [...(hold.get(to) || []), id]); }
    const was = i && L[i - 1], w = was && was[2] === "fight" && t - was[1] < FLINCH && aimOf(was[4] || ""); // a blow lands when the leg that leads up to it ends
    if (w && w[0] === "Fighting with" && !(was[1] - was[0] > .05 && g[2] === "fight" && g[1] - g[0] < .05)) { const q = names.get(w[1]) || M.people.find(p => p.name === w[1])?.id; if (q) { a.blow = { to: q, k: (t - was[1]) / STRIKE }; if (!(known && !hurtAt(q, was[1]))) hits.set(q, { by: id, k: (t - was[1]) / FLINCH }); else hits.has(q) || hits.set(q, { by: id, k: (t - was[1]) / FLINCH, miss: true }); } }
  }
  for (const r of mind.shotsAt(t)) if (t - r.t < .035 + FLINCH && t - r.t >= .035 && r.hit) hits.set(r.at, { from: r.from, k: (t - r.t - .035) / FLINCH });
  for (const [id, a] of ats) if (a.to && /Fighting|Grabbing|Holding|ying|Standing over|Binding|Struggling/.test(a.verb)) { const l = near.get(a.to) || near.set(a.to, []).get(a.to); l.push(id); }
  return now = { t, ats, names, hits, hold, near, known };
}
const hurtAt = (id, t) => { const l = rows.get(id); return !!l && l.some(r => r.lost && Math.abs(r.t - t) < .03); };
export const inFight = id => { const a = now.ats?.get(id); return !!a && (/Fighting|Grabbing|Holding|Tying|Aiming|Snarling|Struggling/.test(a.verb || "") || now.hits.has(id) || (now.near.get(id) || []).length > 0); };
export const showsBar = (id, b) => known && b.state !== "dead" && (b.hp < 95 || b.state === "held" || inFight(id));

const DOWN = /lying beaten|^Lying on the ground/, whyOf = g => g?.[4] || "";
function lies(a, b) { // knocked down: said outright, or in between two moments of lying there, such as a call for help
  if (known) return b.state === "down" || DOWN.test(a.why || ""); if (DOWN.test(a.why || "")) return true; if (a.act !== "talk" && a.act !== "stand" || !a.L) return false;
  let i = a.leg, j = a.leg; while (i > 0 && a.L[i][2] === "talk") i--; while (j < a.L.length - 1 && a.L[j][2] === "talk") j++; return DOWN.test(whyOf(a.L[i])) && DOWN.test(whyOf(a.L[j]));
}
export function stateOf(id, a, b) {
  if (lies(a, b)) return "down"; const why = a.why || ""; if (b.state === "tied" || b.state === "jail") return b.state; if (/tied up|^Being led away|at the ropes/.test(why)) return "tied"; if (/^Being locked|locked in the jail|^Locked in|at the door$/.test(why)) return "jail";
  return b.state === "held" || now.hold.get(id)?.length || /^Being held|held by|get free$/.test(why) ? "held" : "";
}
const beatOf = (id, ms, n = 2) => Math.floor(performance.now() / ms + id.charCodeAt(1) * .37 + id.length) % n;
// The picture somebody needs: { view, act, f, flip, to: where they lean or step to, reach, shake, tied }. null: nothing special.
export function pose(id, a, b, c) { // c: { moving: whether hands move at all, gate: (x, y) => the nearest gate, blocked }
  const state = stateOf(id, a, b), why = a.why || "", o = { state, tied: state === "tied" }, live = c.moving, tick = (ms, n) => live ? beatOf(id, ms, n) : 0, other = a.to && now.ats.get(a.to), work = (act, f, x) => Object.assign(o, { view: "work", act, f }, x), face = q => { if (q) o.flip = q.x < a.x; };
  const hit = live && now.hits.get(id), by = hit && (hit.from ? { x: hit.from[0] } : now.ats.get(hit.by));
  if (state === "down") return Object.assign(o, { view: "lie", act: "down", f: tick(1100), hit });
  if (a.act === "sleep") return null;
  if (/^Working at the (ropes|door)|^Struggling to get free/.test(why)) { work(state === "jail" ? "push" : "struggle", tick(260), { shake: live, flip: tick(1700) === 1 }); if (state === "held") face(now.ats.get(now.hold.get(id)?.[0])); return o; }
  if (a.act === "walk") return state === "tied" ? o : null;
  if (hit && hit.k < 1 && !(a.blow && a.blow.k < 1)) { work("reel", hit.miss ? 1 : 0, { hit }); face(by); if (hit.miss) o.view = "side"; return o; }
  if (a.blow && a.blow.k < 1 && live) { const q = now.ats.get(a.blow.to); work("strike", 1, { to: q, reach: 1.05 }); face(q); return o; }
  if (state === "tied" || state === "jail") return Object.assign(o, { view: "sit", act: "", f: 0 });
  if (state === "held") { const h = now.ats.get(now.hold.get(id)?.[0]); face(h); return Object.assign(o, { view: h ? "side" : "front", act: "", f: 0 }); }
  if (other) face(other);
  switch (other ? a.verb : "") {
    case "Fighting with": { const g = a.L[a.leg], left = g[1] - now.t; return work("strike", live && left < .045 ? 0 : 2); }
    case "Grabbing": case "Taking things from": case "Holding": case "Trying to tie up": return work("hold", tick(380), { to: other, reach: .8 });
    case "Tying up": return work("bind", tick(260), { to: other, reach: .8 });
    case "Setting": return work("bind", tick(260), { to: other, reach: .8 });
    case "Standing over": return work("strike", live && tick(900) ? 0 : 2, { to: other, reach: 1 });
    case "Binding": return work("tend", tick(420), { to: other, reach: .85 });
    case "Snarling at": return work("strike", tick(500) ? 2 : 0, { shake: live });
    case "Facing": return work("strike", 2);
    case "Aiming at": { const g = a.L[a.leg], k = (now.t - g[0]) / Math.max(.001, g[1] - g[0]), shot = a.leg && /^Aiming/.test(whyOf(a.L[a.leg - 1])); return work("aim", !live ? 1 : shot && k < .25 ? 2 : k < .5 ? 0 : 1); }
    case "Giving something to": return work("give", tick(600), { to: other, reach: 1 });
    case "Shouting to": return work("shout", tick(300));
    case "Talking with": case "Teaching": if (Math.abs(other.x - a.x) < 9 && !mind.talkAt(now.t, id)[0]) return Object.assign(o, { view: "side", act: "", f: 0, nod: live }); return null;
  }
  if (a.act === "chop" && /gate/.test(why)) { const g = a.L[a.leg], gate = c.gate(a.x, a.y), first = !/gate/.test(whyOf(a.L[a.leg - 1])), k = now.t - g[0], struck = live && !first && k < .02; face(gate); return work(/^Kicking/.test(why) ? "kick" : "strike", struck ? 1 : 0, { gate: struck ? { ...gate, k: k / .02, n: a.leg } : null }); }
  if (/^(Barring|Opening) the gate/.test(why)) { face(c.gate(a.x, a.y)); return work("push", tick(300)); }
  if (/^Aiming at/.test(why)) return work("aim", tick(700));
  if (/^Binding their own|^Looking at the wounds/.test(why)) return work("bind", tick(420));
  if (/^Getting up|^Catching their breath/.test(why)) return work("hunch", 0);
  if (/^Reeling/.test(why)) return work("reel", tick(420), { shake: live });
  if (/^Searching the (?!woods)|^Washing at/.test(why)) return work("search", tick(330), { dust: live && /^Searching/.test(why) });
  if (/^Shouting to/.test(why)) return work("shout", tick(300), { flip: a.leg % 2 === 1 });
  if (/^Standing guard|^Walking the edge|^Looking out/.test(why)) return work("strike", 2, { flip: tick(2600) === 1 });
  if (/^Looking (around|for)/.test(why)) return Object.assign(o, { view: ["side", "front", "side", "back"][tick(900, 4)], act: "", f: 0, flip: tick(900, 4) === 2 });
  if (/^(Thinking|Working out what|Making up)/.test(why)) return work("think", 0, { flip: a.leg % 2 === 1 });
  if (/^Reading and writing|^Counting/.test(why)) return work("write", tick(500));
  if (/^Standing at the market/.test(why)) return Object.assign(o, { view: "front", act: "", f: 0 });
  if (a.act === "fetch") return work("lift", tick(800));
  if (a.act === "eat") return work("eat", tick(520), { flip: a.x > 78.5 });
  if (a.act === "rest" || /^Sitting by the fire/.test(why) && !mind.talkAt(now.t, id)[0]) return Object.assign(o, { view: "sit", act: "", f: 0, flip: false });
  return null;
}
// Where somebody is drawn: people fighting, holding or tending step right up to each other, side by side, instead of reaching across a gap.
const steps = new Map();
export function step(id, a, o, c, dt) {
  let x = 0, y = 0; const q = o?.to; if (q && c.moving) {
    const l = now.near.get(a.to || a.blow?.to) || [], n = Math.max(0, l.indexOf(id)), back = q.to === id && /Fighting|Grabbing/.test(q.verb || "") ? .5 : 1, side = Math.abs(a.x - q.x) > .35 ? Math.sign(a.x - q.x) : n % 2 ? 1 : -1, wx = q.x + side * o.reach - a.x, wy = q.y + [.06, -.3, .4, -.6, .7][n % 5] - a.y, d = Math.hypot(wx, wy), k = Math.min(1, 1.9 / (d || 1)) * back;
    if (d < 4 && !c.blocked(a.x + wx * k, a.y + wy * k)) { x = wx * k; y = wy * k; }
  }
  const s = steps.get(id) || { x: 0, y: 0, t: now.t }; if (!c.moving || Math.abs(now.t - s.t) > .4) { s.x = x; s.y = y; } else { const k = 1 - Math.exp(-Math.min(.1, dt) * 16); s.x += (x - s.x) * k; s.y += (y - s.y) * k; } s.t = now.t; if (Math.abs(s.x) + Math.abs(s.y) < .01) { if (!x && !y) { steps.delete(id); return s; } } steps.set(id, s); if (o && q && Math.abs(q.x - a.x - s.x) > .2) o.flip = q.x < a.x + s.x; return s;
}
export const stepOf = id => steps.get(id) || { x: 0, y: 0 };
