// What people think, say, remember and know, read back from a recording.
export const FEEL = { "-5": "hates", "-4": "can't stand", "-3": "distrusts", "-2": "wary of", "-1": "cool towards", 0: "unsure about", 1: "gets on with", 2: "likes", 3: "fond of", 4: "loves", 5: "devoted to" };
const DO = { talk: "to talk to", gather: "to call everyone to the fire", hoard: "to take extra food in secret", give: "to bring food to", count: "to count the granary", nothing: "to carry on as usual", forage: "to gather wild food", fish: "to go fishing", hunt: "to go hunting", wood: "to cut timber", build: "to work on the building", farm: "to work the fields", craft: "to mend tools", watch: "to keep watch", explore: "to go exploring", teach: "to teach", court: "to ask to share a home and a life:", try: "to follow up something odd" };
export const deedText = (r, name) => `${DO[r.do] || r.do}${r.with && /talk|give|teach|court/.test(r.do) ? " " + name(r.with) : ""}${r.about ? `: ${r.about.replace(/\.$/, "")}` : ""}`;
export let talks = [], rows = [];
let packs = [];
export const packOf = (id, t) => { const r = packs.findLast(r => r.who === id && r.t <= t); return r ? { bag: r.bag || (r.has.backpack ? "backpack" : r.has.basket ? "basket" : null), wood: r.has.wood || 0, arms: r.arms, side: r.side } : null; };
// Arrows in the air or sticking in the ground, and weapons lying about
let shots = [], lying = [], moves = [];
export const movesAt = t => { const o = []; for (let i = moves.length - 1; i >= 0 && moves[i].t > t - 2; i--) if (moves[i].t <= t && t < moves[i].until + .03) o.push(moves[i]); return o; }; // what monsters are getting ready to do
export const lastMove = (id, t) => { for (let i = moves.length - 1; i >= 0; i--) if (moves[i].t <= t && moves[i].who === id) return moves[i]; };
export const shotsAt = t => { const o = []; for (let i = shots.length - 1; i >= 0 && shots[i].t > t - 2; i--) if (shots[i].t <= t) o.push(shots[i]); return o; };
export const lyingAt = t => lying.findLast(r => r.t <= t)?.list || [];
let remains = []; // the dead: [id, x, y, "lies" | "carried" | "grave", who carries it, where its grave is being dug]
export const remainsAt = t => remains.findLast(r => r.t <= t)?.list || [];
export let bodies = []; // how hurt people are and what state they are in, whenever that changes
// What somebody carries, in words
export function carries(id, t) {
  const r = packs.findLast(r => r.who === id && r.t <= t); if (!r) return "";
  const food = { berries: "berries", fish: "fish", meat: "meat", cabbages: "cabbages", roots: "roots", grain: "bread" }, l = Object.entries(r.has).filter(([k]) => food[k]), n = l.reduce((s, [, v]) => s + v, 0), out = [];
  if (l.length) out.push(`food for ${n < .8 ? "half a day" : n < 1.3 ? "a day" : Math.round(n) + " days"} (${l.map(([k]) => food[k]).join(", ")})`); if (r.has.wood) out.push("firewood"); for (const k of r.arms || []) out.push(k === "armour" ? k : `${/^[aeiou]/.test(k) ? "an" : "a"} ${k}`); for (const [k, n] of Object.entries(r.has)) if (k === "basket" || k === "backpack") out.push(`a spare ${k}`); else if (!food[k] && k !== "wood") out.push(k === "iron" ? (n > 1 ? `${Math.round(n)} lumps of iron` : "a lump of iron") : n > 1 ? `${Math.round(n)} ${k}${k.endsWith("s") ? "" : "s"}` : `${/s$/.test(k) && !/ss$/.test(k) ? "" : /^[aeiou]/.test(k) ? "an " : "a "}${k}`);
  return `${out.length ? out.join(" and ") : "nothing"}${r.bag ? `, ${out.length ? `in a ${r.bag}` : `but has a ${r.bag}`}` : ""}`;
}
export function load(list) { rows = list; packs = list.filter(r => r.k === "pack"); shots = list.filter(r => r.k === "shot"); moves = list.filter(r => r.k === "move"); lying = list.filter(r => r.k === "lying"); remains = list.filter(r => r.k === "remains"); talks = list.filter(r => r.k === "talk"); bodies = list.filter(r => r.k === "body"); acts = list.filter(r => r.k === "act"); did = new Map(list.filter(r => r.k === "did").map(r => [r.ask, r])); }
export let acts = [], did = new Map(); // every action anyone chose, and what came of it
// ---- know-how, languages and the storyteller's notes --------------------------------------------------------
export const SKILL = { farm: "Farming", forage: "Finding wild food", fish: "Fishing", hunt: "Hunting", wood: "Felling timber", build: "Building", craft: "Craft and metal" };
export let lore = [], story = null; export const setLore = l => lore = l, setStory = s => story = s;
export function learned(id, t) { const o = { skills: {}, tongues: {}, knows: {}, master: null, clues: [] }; for (const r of lore) { if (r.t > t) break; if (r.who !== id) continue; if (r.k === "skill") o.skills[r.skill] = r.level; else if (r.k === "tongue") o.tongues[r.tongue] = r.level; else if (r.k === "know") { o.knows[r.what] = r; o.clues = o.clues.filter(c => c.what !== r.what); } else if (r.k === "master") o.master = r; else if (r.k === "clue") o.clues.push(r); else if (r.k === "gaveup") o.clues = o.clues.filter(c => c.what !== r.what); } return o; }
export function crafts(t) { const o = {}; for (const r of lore) { if (r.t > t) break; if (r.k === "find") o[r.what] = { ...r, knows: o[r.what]?.knows || new Set(), lost: null }; else if (r.k === "know" && o[r.what]) o[r.what].knows.add(r.who); else if (r.k === "lost" && o[r.what]) o[r.what].lost = r; } return o; }
export const talkAt = (t, who) => talks.filter(k => k.t <= t && t < k.t1 && (!who || k.who.includes(who)));
export const lineAt = (k, t) => { let n = 0; while (n + 1 < k.lines.length && k.lines[n + 1].t <= t) n++; return n; };
export const lineEnd = (k, n) => n + 1 < k.lines.length ? k.lines[n + 1].t : k.t1;

// What people know about somebody at a moment, from most to least widely known: { what, saw: ids, heard: ids }.
export function reputation(id, t) {
  const by = new Map(), last = new Map();
  for (const r of rows) { if (r.t > t) break; if (r.k === "word" && r.about === id) { if (r.key.startsWith("kept ")) last.delete(r.who + "said " + r.key.slice(5)); last.set(r.who + r.key, r); } }
  for (const r of last.values()) { const k = r.by.length ? r.what : r.key, o = by.get(k) || { what: r.what, saw: [], heard: [], said: new Set(), t: 0 }; (r.by.length ? o.heard : o.saw).push(r.who); r.by.forEach(i => o.said.add(i)); o.t = Math.max(o.t, r.t); by.set(k, o); }
  return [...by.values()].sort((a, b) => b.saw.length + b.heard.length - a.saw.length - a.heard.length || b.t - a.t);
}

// Everything in one person's head at a moment.
export function mindAt(id, t) {
  const m = { mem: [], bonds: {}, thought: null, plan: null, story: null, want: null, places: {}, talks: [], goals: [], past: [], digest: null, known: {} }, gone = new Set();
  for (const r of rows) {
    if (r.t > t) break;
    if (r.k === "talk" ? !(r.who.includes(id) || r.heard.includes(id)) : r.who !== id) continue;
    if (r.k === "mem") m.mem.push(r); else if (r.k === "digest") m.digest = r; else if (r.k === "word") { const l = m.known[r.about] ||= {}; if (r.key.startsWith("kept ")) delete l["said " + r.key.slice(5)]; l[r.key] = r; } else if (r.k === "fade") gone.add(r.id); else if (r.k === "bond") m.bonds[r.to] = r; else if (r.k === "thought") m.thought = r; else if (r.k === "plan") m.plan = r; else if (r.k === "goal") { const was = m.goals.find(g => g.id === r.id); m.goals = m.goals.filter(g => g !== was); if (r.change === "new" || r.change === "update" || r.change === "early" || r.change === "kept") m.goals.push({ ...r, since: was?.since ?? r.t }); else m.past.push({ ...r, since: was?.since ?? r.t }); }
    else if (r.k === "story") { m.story = r.story; m.want = r.want; } else if (r.k === "place") { if (r.by === null || !m.places[r.name]) m.places[r.name] = r; } else if (r.k === "talk") m.talks.push(r);
  }
  m.lost = m.mem.filter(r => gone.has(r.id)).length; m.mem = m.mem.filter(r => !gone.has(r.id)); return m;
}

// ---- eyesight: the same rule the simulation uses ---------------------------------------------------------
const FAR = 70, TURN = Array.from({ length: 512 }, (_, i) => [Math.cos(i * Math.PI / 256), Math.sin(i * Math.PI / 256)]);
let murk = null, murkOf = null, kept = null, keptKey = "";
export function view(x, y, r, map, wall, version) {
  x |= 0; y |= 0; const key = `${x},${y},${r},${version}`; if (key === keptKey) return kept;
  if (murkOf !== version) { murkOf = version; murk = new Float32Array(map.w * map.h); for (let j = 0; j < map.h; j++) for (let i = 0; i < map.w; i++) murk[j * map.w + i] = map.terrain[j].charCodeAt(i) === 69 ? 7 : 1; for (const k in wall) if (!wall[k].startsWith("fence") && !wall[k].includes(":")) { const [i, j] = k.split(",").map(Number); murk[j * map.w + i] = 999; } }
  const out = new Uint8Array(map.w * map.h); out[y * map.w + x] = 1;
  for (const [dx, dy] of TURN) for (let n = 1, used = 0; n <= r && used < r; n++) { const i = Math.floor(x + .5 + dx * n), j = Math.floor(y + .5 + dy * n); if (i < 0 || j < 0 || i >= map.w || j >= map.h) break; const q = j * map.w + i; out[q] = 1; used += murk[q]; }
  keptKey = key; return kept = out;
}
export const rangeAt = (t, sky, winter) => { const h = t % 24, dusk = winter ? 17.5 : 19.6; if (h < 5 || h > dusk + 1) return 7; const r = { clear: FAR, cloudy: FAR, rain: 40, snow: 24, storm: 18, blizzard: 9 }[sky] ?? FAR; return h < 5.8 || h > dusk ? Math.min(r, 24) : r; };
const unpacked = new Map();
export function unpack(s) { // a packed map of everywhere someone has seen
  if (!s) return null; if (unpacked.has(s)) return unpacked.get(s); unpacked.set(s, null); if (unpacked.size > 60) unpacked.delete(unpacked.keys().next().value);
  const bytes = Uint8Array.from(atob(s), c => c.charCodeAt(0));
  new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate"))).arrayBuffer().then(b => unpacked.set(s, new Uint8Array(b))); return null;
}
let fogCv = null, lastFog = null;
export function fog(ctx, map, known, now, X, Y, z) {
  if (known) lastFog = known; else known = lastFog; if (!known) return;
  fogCv ||= new OffscreenCanvas(map.w, map.h); const g = fogCv.getContext("2d"), im = g.createImageData(map.w, map.h);
  for (let i = 0; i < map.w * map.h; i++) { im.data[i * 4] = 14; im.data[i * 4 + 1] = 16; im.data[i * 4 + 2] = 22; im.data[i * 4 + 3] = now?.[i] ? 0 : known[i >> 3] >> (i & 7) & 1 ? 120 : 238; }
  g.putImageData(im, 0, 0); ctx.imageSmoothingEnabled = true; ctx.drawImage(fogCv, X, Y, map.w * z, map.h * z);
}
