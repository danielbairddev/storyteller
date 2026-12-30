import { SHEETS, TEXTURES, draw, stamp, pic } from "/viewer/art.js";
import { INK, WALL, GRASS, block, doorPic, windowPic, roofPic, groundPic, figure, looksOf, shadowOf, thing } from "/viewer/pixel.js";
import * as mind from "/viewer/mind.js";
import * as moves from "/viewer/moves.js";
const $ = id => document.getElementById(id), DAY = 24, SEASONS = ["spring", "summer", "autumn", "winter"];
const cv = $("map"), screen2d = cv.getContext("2d"), params = new URLSearchParams(location.search);
let rec = params.get("run") || "alderford", M, map, events = [], chunks = new Map(), t = 0, playing = true, speed = 1, tab = "chronicle", sel = null, follow = false, roofMode = "auto", showThoughts = true, eyes = false, part = "now";
const live = /^\/play/.test(location.pathname) ? (await import("/viewer/play.js")).default : null; if (live) { rec = "live"; showThoughts = false; eyes = true; tab = "me"; }
const cam = { x: 78, y: 68, z: 26 }, SPEEDS = [[.5, "half"], [1, "1×"], [3, "3×"], [10, "10×"], [30, "30×"], [120, "120×"], [600, "600×"]], HOURS_PER_SEC = .05; // 1× is as fast as in a live world: 20 seconds to the hour, so that fights look right
const json = async u => { const r = await fetch(u); if (!r.ok) throw new Error(u); return r.json(); };
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// ---- the recording ----------------------------------------------------------------------------
const saved = { n: -1, logs: {} }; // the finished pieces of a recording. Whatever is still being worked out is in now.json
async function refresh() {
  const m = await json(`/recordings/${rec}/manifest.json`);
  if (M && m.chunks === saved.n && m.upto === M.upto && m.complete === M.complete && !m.waiting === !M.waiting && !m.stopped === !M.stopped) return; if (M && (m.chunks < saved.n || m.seed !== M.seed)) return location.reload();
  const lines = async f => { const r = await fetch(`/recordings/${rec}/${f}.json`); return r.ok ? (await r.text()).trim().split("\n").filter(Boolean).map(l => JSON.parse(l)) : []; }, NAMES = ["events", "minds", "lore"];
  if (scene || m.chunks !== saved.n) { const got = await Promise.all(NAMES.map(lines)); NAMES.forEach((k, i) => saved.logs[k] = got[i]); }
  const now = !scene && m.upto != null ? await json(`/recordings/${rec}/now.json`).catch(() => null) : null, more = now?.n === m.chunks ? now : null;
  if (scene) { const c = await json(`/recordings/${rec}/chunk_00000.json`); chunks.set(0, c); S = { n: -1 }; } else if (saved.n >= 0 && saved.n < m.chunks) { chunks.delete(saved.n); S = { n: -1 }; }
  saved.n = m.chunks; if (more) { chunks.set(m.chunks, more.chunk); if (S.n === m.chunks) S = { n: -1 }; m.chunks++; m.end = more.upto; }
  const all = k => [...saved.logs[k], ...more?.logs[k] || []].sort((a, b) => a.t - b.t);
  m.fields ||= map.fields; M = m; events = all("events"); mind.load(all("minds")); mind.setLore(all("lore")); $("minds").textContent = M.minds ? `Minds: ${M.minds}` : "Simple rules, no thoughts"; $("thoughts").hidden = !M.minds; document.querySelector("[data-tab=talk]").hidden = !M.minds;
  M.byId = Object.fromEntries(M.people.map(p => [p.id, p])); drawTicks(); panel(true);
}
async function readStory() { const r = await fetch(`/recordings/${rec}/story.json`), s = r.ok ? await r.json() : null; if (s?.upto !== mind.story?.upto) { mind.setStory(s); panel(true); } }
function chunkAt(time) {
  if (live) return live.chunk ? [0, live.chunk] : null;
  const n = Math.min(M.chunks - 1, Math.floor(time / M.chunkHours)), want = i => { if (i < 0 || i >= M.chunks || chunks.has(i)) return; chunks.set(i, null); json(`/recordings/${rec}/chunk_${String(i).padStart(5, "0")}.json`).then(c => chunks.set(i, c), () => chunks.delete(i)); };
  want(n); want(n + 1); for (const k of chunks.keys()) if (Math.abs(k - n) > 5) chunks.delete(k);
  const c = chunks.get(n); return c ? [n, c] : null;
}
// The state of every block, field and tree at the current moment.
let S = { n: -1 };
function world(time) {
  const got = chunkAt(time); if (!got) return null; const [n, c] = got;
  if (S.n !== n || S.run !== rec || time < S.t) { S = { n, run: rec, i: 0, c, o: { ...c.start.o }, f: [...c.start.f].map(Number), floor: { ...c.start.floor }, wall: { ...c.start.wall }, roof: { ...c.start.roof }, v: Math.random() }; }
  while (S.i < c.changes.length && c.changes[S.i][0] <= time) { const [, k, i, v] = c.changes[S.i++]; if (k === "o") { if (v === null) delete S.o[i]; else S.o[i] = v; } else if (k === "f") S.f[i] = v; else { S[k][i] = v; S.v = Math.random(); } }
  S.t = time; S.day = c.days[Math.min(c.days.length - 1, Math.max(0, Math.floor((time - c.t0) / DAY)))]; return S;
}
// Where someone is, and what they're doing, at a moment.
function at(id, time, c) {
  if (live && id === live.me && !live.led) return live.where();
  const L = c.legs[id]; if (!L || !L.length || time < L[0][0]) return null; let a = 0, b = L.length - 1;
  while (a < b) { const m = (a + b + 1) >> 1; if (L[m][0] <= time) a = m; else b = m - 1; }
  const [t0, t1, act, p, why] = L[a]; if (act !== "walk" || p.length < 4) return { x: p[0], y: p[1], act, why, leg: a, L };
  let len = 0; const segs = []; for (let i = 0; i + 3 < p.length; i += 2) { const d = Math.hypot(p[i + 2] - p[i], p[i + 3] - p[i + 1]); segs.push(d); len += d; }
  const f = Math.min(1, (time - t0) / Math.max(1e-6, t1 - t0)); let d = f * len;
  for (let i = 0; i < segs.length; i++) { if (d <= segs[i] || i === segs.length - 1) { const k = segs[i] ? Math.min(1, d / segs[i]) : 0, j = i * 2, dx = p[j + 2] - p[j], dy = p[j + 3] - p[j + 1]; return { x: p[j] + dx * k, y: p[j + 1] + dy * k, act: f >= 1 ? "stand" : "walk", why, dx, dy, dist: f * len, leg: a, L }; } d -= segs[i]; }
}
const hourOf = h => nightless(h) ? `hour ${Math.floor(h % 24) + 1}` : clock(h), clock = h => `${String(Math.floor(h % 24)).padStart(2, "0")}:${String(Math.floor(h % 1 * 60)).padStart(2, "0")}`;
const nightless = time => M.nightless != null && time >= M.nightless * DAY; // from this day on, a day only counts the weather and the seasons
const season = time => Math.floor(time / DAY) % M.yearDays / 24 | 0;
const dateOf = time => { const d = Math.floor(time / DAY); return `Day ${d % 24 + 1} of ${SEASONS[season(time)]}, year ${Math.floor(d / M.yearDays) + 1}`; };
const latest = (rows, i, v, id, time, start) => { let out = start; for (const r of rows || []) if (r[i] === id && r[0] <= time) out = r[v]; return out; };
const homeOf = (p, time) => { const moves = (M.homes || []).filter(r => r[1] === p.id); return moves.length ? latest(moves, 1, 2, p.id, time, p.home0 ?? moves[0][2]) : p.home; };
const roleOf = (p, time) => latest(M.roles, 1, 2, p.id, time, (M.roles || []).some(r => r[1] === p.id) ? "child" : p.role), grownAt = p => p.grown ?? 13, jobOf = (p, time) => ageOf(p, time) < grownAt(p) ? "child" : roleOf(p, time);
const isFolk = p => p.race !== "goblin" && p.race !== "beast", raceOf = p => p.race && p.race !== "human" && isFolk(p) ? p.race : "", mateOf = (p, time) => { let m = null; for (const [at, a, b] of M.unions || []) if (at <= time && (a === p.id || b === p.id)) m = a === p.id ? b : a; return m || (p.partner && !(M.unions || []).some(u => u.includes(p.id)) ? p.partner : null); };
const ageOf = (p, time) => p.dob != null ? Math.floor((time - p.dob) / DAY / M.yearDays) : p.born != null ? Math.floor((time - p.born) / DAY / M.yearDays) : p.age0 + Math.floor(time / DAY / M.yearDays);
const isAlive = (p, time) => (p.left == null || time < p.left) && (p.came == null || time >= p.came) && (p.born == null || time >= p.born) && (p.died == null || time < p.died);

// ---- ground: painted in squares of 16 tiles, a few a frame ------------------------------------------
const GROUND = {}, SQ = 16;
let paintUntil = 0;
const hash = (x, y) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) | 0; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; };
function ground(cx, cy, look) {
  const key = `${cx},${cy},${look}`; if (GROUND[key]) return GROUND[key]; if (performance.now() > paintUntil) { for (const l of [2, 1, 3, 4, 0]) if (GROUND[`${cx},${cy},${l}`]) return GROUND[`${cx},${cy},${l}`]; return null; }
  return GROUND[key] = groundPic(map.terrain, map.w, map.h, cx, cy, look, SQ);
}
const lookOf = (time, day) => { const s = season(time); return s < 3 ? s : day && (day.sky === "snow" || day.sky === "blizzard" || day.temp <= 0) ? 4 : 3; };

// ---- drawing the world -----------------------------------------------------------------------------
let ctx = screen2d, W = 0, H = 0, hover = null, buildingsOpen = {}, hits = [], last = 0, stalled = false;
const sx = x => (x - cam.x) * cam.z + W / 2, sy = y => (y - cam.y) * cam.z + H / 2, wx = X => (X - W / 2) / cam.z + cam.x, wy = Y => (Y - H / 2) / cam.z + cam.y;
function fitScene() { if (scene && M.view) { const [x0, y0, x1, y1] = M.view; cam.x = (x0 + x1) / 2; cam.y = (y0 + y1) / 2; const fit = Math.max(10, Math.min(64, W / (x1 - x0 + 8), H / (y1 - y0 + 7))); raw = cam.z = snap(fit) > fit * 1.05 ? snap(fit * .6) : snap(fit); } }
function resize() { const r = devicePixelRatio || 1; W = cv.clientWidth; H = cv.clientHeight; cv.width = W * r; cv.height = H * r; screen2d.setTransform(r, 0, 0, r, 0, 0); if (M) drawTicks(); }
// The world is painted small, at 16 pixels to a tile, and then blown up by a whole number, so that every pixel on screen has the same size.
const Q = 16, low = new OffscreenCanvas(16, 16), lowCtx = low.getContext("2d");
function snap(z) { const u = Q / (devicePixelRatio || 1); return z < u * .8 ? z : Math.max(1, Math.round(z / u)) * u; }
let point = null, under = null; const TREES = new Set(["oak", "birch", "pine", "dead tree"]);
const RUIN = new Set(SHEETS[11][1]);
function objectName(o, i, s, se, look) {
  const c = s.o[i]; if (c === "gone") return null; if (c === "tree stump") return "tree stump"; if (o.k === "berry bush") return `berry bush ${c === "picked" ? 4 : [2, 3, 3, 1][se]}`; const snow = look === 4 ? " snow" : "";
  if (o.k === "oak") return look === 4 ? "oak snow" : se === 2 ? "oak autumn" : se === 3 ? "dead tree" : "oak"; if (o.k === "birch") return se === 3 ? "dead tree" + snow : se === 2 ? "birch autumn" : "birch"; return /^(pine|dead tree|leafy bush)$/.test(o.k) ? o.k + snow : o.k;
}
const roleRow = (p, age, role = roleOf(p, t)) => age < Math.min(13, grownAt(p)) ? "child" : role === "traveller" || role === "god" ? "trader" : role === "elder" || age > (p.old ?? 62) ? "elder" : ["smith", "hunter", "trader", "fighter"].includes(role) ? role : p.sex === "f" ? "woman farmer" : "man farmer";
const WORK = new Set(["farm", "forage", "chop", "build", "craft", "cook", "hunt", "explore", "fish", "fight"]);

function frame(now) {
  requestAnimationFrame(frame); const dt = Math.min(.1, (now - last) / 1000); last = now; if (!M || !map) return;
  const talk = !live && linger && speed <= 10 && !fighting() && inFocus(); if (live) { t = live.step(dt, t); const a = live.me && live.where(); if (a) { const k = Math.min(1, dt * 7); cam.x += (a.x - cam.x) * k; cam.y += (a.y - .8 - cam.y) * k; } } else if (playing && !stalled) { t += talk ? dt * speed / Math.min(speed, 1) * readRate(talk) : dt * speed * HOURS_PER_SEC; if (t >= M.end - .01) { t = M.end - .01; if (M.complete) setPlay(false); } }
  if (scene && M.upto != null) t = Math.min(t, M.upto); t = Math.max(t, 0); const s = world(t); stalled = !s; if (!s) { $("status").textContent = "Loading"; return; }
  if (follow && sel?.p) { const a = at(sel.p, t, s.c); if (a) { cam.x += (a.x - cam.x) * Math.min(1, dt * 6); cam.y += (a.y - .8 - cam.y) * Math.min(1, dt * 6); } }
  render(s, dt); ui(s);
}
// The conversation being watched: the selected person's, or whichever is nearest the middle of the screen.
function inFocus() {
  const on = mind.talkAt(t); if (!on.length) return null; if (sel?.p) { const mine = on.find(k => k.who.includes(sel.p)); if (mine || follow) return mine || null; }
  const near = on.map(k => [Math.hypot(k.at[0] - cam.x, k.at[1] - cam.y), k]).sort((a, b) => a[0] - b[0])[0]; return Math.abs(sx(near[1].at[0]) - W / 2) < W * .48 && Math.abs(sy(near[1].at[1]) - H / 2) < H * .48 && cam.z > 12 ? near[1] : null;
}
// What was heard is only shown in a foreign tongue when most of those listening didn't follow it, and never for a player's own words.
const strange = (k, l) => l.raw && !M.byId[l.who]?.player && Object.keys(l.got || {}).length * 2 > new Set([...k.who, ...(k.heard || [])].filter(i => i !== l.who)).size;
const readRate = k => { const n = mind.lineAt(k, t), l = k.lines[n], sec = 1.3 + l.say.length / 17 + (showThoughts ? l.thought.length / 26 : 0); return (mind.lineEnd(k, n) - l.t) / sec; };
let said = "", linger = true, kept = null; // linger: time slows down while people talk, so that everything can be read
function bubble(s) {
  if (live) return live.bubbles(s);
  const el = $("bubble"), at0 = performance.now(); let k = speed <= 10 ? inFocus() : null, n = k ? mind.lineAt(k, t) : 0;
  if (linger) kept = null; else if (k) { if (kept?.k !== k || kept.n !== n) kept = { k, n, until: at0 + 1500 + k.lines[n].say.length * 35 }; } else if (kept && at0 < kept.until && t >= kept.k.t) ({ k, n } = kept); // without slowing down, words stay up a moment longer
  if (!k) { if (said) { el.hidden = true; said = ""; } return; }
  const l = k.lines[n], a = at(l.who, t, s.c); if (!a) return; const id = `${k.t},${n},${showThoughts}`;
  if (id !== said) { said = id; el.innerHTML = `<b>${esc(M.byId[l.who].name)}${strange(k, l) ? `<small> in ${esc(M.tongues?.[l.in] || l.in)}</small>` : ""}</b>${showThoughts && l.thought ? `<i>${esc(l.thought)}</i>` : ""}${strange(k, l) ? `<p class="raw">${esc(l.raw)}</p>` : ""}<p>${esc(l.say)}</p>`; el.hidden = false; }
  const w = el.offsetWidth, h = el.offsetHeight, X = Math.max(8, Math.min(W - w - 8, sx(a.x) - w / 2)), Y = Math.max(56, Math.min(H - h - 8, sy(a.y - 1.75) - h - 8)); el.style.transform = `translate(${X | 0}px,${Y | 0}px)`; el.style.setProperty("--tip", Math.max(14, Math.min(w - 14, sx(a.x) - X)) + "px");
}
function sight(s) { // the world as the selected person knows it
  const who = live ? live.me : sel?.p; if (!eyes || !who) return; const a = at(who, t, s.c); if (!a) return; const i = Math.max(0, Math.floor((t - s.c.t0) / DAY)); let packed = live ? live.seen : s.c.start.seen?.[who]; if (!live) for (let d = 0; d < i; d++) packed = s.c.days[d]?.seen?.[who] || packed; packed ||= s.c.days[i]?.seen?.[who];
  mind.fog(ctx, map, mind.unpack(packed), a.act === "sleep" ? null : mind.view(a.x, a.y, mind.rangeAt(nightless(t) ? 12 : t, s.day.sky, season(t) === 3), map, s.wall, S.v), sx(0), sy(0), cam.z);
  ctx.font = "600 12px Avenir Next, sans-serif"; ctx.textAlign = "center"; ctx.lineWidth = 4; ctx.strokeStyle = "#0e1016"; for (const [n, q] of Object.entries(mind.mindAt(who, t).places)) { const T = q.by ? `${n}?` : n; ctx.strokeText(T, sx(q.x), sy(q.y)); ctx.fillStyle = q.by ? "#c9b98a" : "#ffe2a0"; ctx.fillText(T, sx(q.x), sy(q.y)); }
}
function render(s, dt) {
  const real = { x: cam.x, y: cam.y, z: snap(cam.z), W, H }; cam.z = real.z; under = point && [wx(point[0]), wy(point[1])]; const bw = 2 * Math.ceil(W / real.z * Q / 2 + 1), bh = 2 * Math.ceil(H / real.z * Q / 2 + 1);
  if (low.width < bw || low.height < bh || low.width > bw * 1.6) { low.width = bw; low.height = bh; } W = bw; H = bh; cam.x = Math.round(cam.x * Q) / Q; cam.y = Math.round(cam.y * Q) / Q; cam.z = Q; ctx = lowCtx;
  try { world2d(s, dt, real.z); } finally { const at = [cam.x, cam.y]; Object.assign(cam, { x: real.x, y: real.y, z: real.z }); W = real.W; H = real.H; ctx = screen2d; const k = real.z / Q, r = devicePixelRatio || 1, on = v => Math.round(v * r) / r; ctx.imageSmoothingEnabled = k * r < .99; ctx.imageSmoothingQuality = "medium"; ctx.drawImage(low, 0, 0, bw, bh, on(sx(at[0]) - bw / 2 * k), on(sy(at[1]) - bh / 2 * k), bw * k, bh * k); }
  light(s); sight(s); if (debug || scene) trails(s); if (scene) labels(s); bubble(s);
  for (const [p, a, top] of hits) if (sel?.p === p.id || hover === p.id || real.z > 46 || live?.close(p.id)) { ctx.font = "600 13px Avenir Next, sans-serif"; ctx.textAlign = "center"; ctx.lineWidth = 4; ctx.strokeStyle = "#1d211ccc"; ctx.strokeText(p.name, sx(a.x), sy(top) - 6); ctx.fillStyle = sel?.p === p.id ? "#ffd98a" : "#fff"; ctx.fillText(p.name, sx(a.x), sy(top) - 6); }
}
function world2d(s, dt, Z) { // Z is the zoom on screen, z the size of a tile in the small picture
  const z = cam.z, x0 = wx(0) - 5, x1 = wx(W) + 5, y0 = wy(0) - 2, y1 = wy(H) + 9, se = season(t), look = lookOf(t, s.day); hits = [];
  ctx.fillStyle = "#1d211c"; ctx.fillRect(0, 0, W, H); ctx.imageSmoothingEnabled = false; paintUntil = performance.now() + 14;
  for (let cy = Math.max(0, Math.floor(y0 / SQ)); cy * SQ < Math.min(map.h, y1); cy++) for (let cx = Math.max(0, Math.floor(x0 / SQ)); cx * SQ < Math.min(map.w, x1); cx++) { const X = Math.floor(sx(cx * SQ)), Y = Math.floor(sy(cy * SQ)); const G = ground(cx, cy, look), gw = Math.floor(sx((cx + 1) * SQ)) - X, gh = Math.floor(sy((cy + 1) * SQ)) - Y; if (G) ctx.drawImage(G, X, Y, gw, gh); else { ctx.fillStyle = GRASS[look]; ctx.fillRect(X, Y, gw, gh); } }
  ctx.fillStyle = "#1d211c"; ctx.fillRect(0, sy(map.h), W, H); ctx.fillRect(sx(map.w), 0, W, H);
  // the bridge deck
  for (let y = Math.max(0, y0 | 0); y < Math.min(map.h, y1); y++) for (let x = Math.max(0, x0 | 0); x < Math.min(map.w, x1); x++) if (map.terrain[y].charCodeAt(x) === 75) ctx.drawImage(block("planks", "floor", x % 3), sx(x), sy(y));
  // which roofs are lifted
  const auto = Z >= 24, B = M.buildings, focus = live?.me ? live.where() : sel?.p ? at(sel.p, t, s.c) : null, unseen = live?.me && eyes ? live.unseen(s, focus) : null;
  for (const b of B) { const inside = p => p && within(b, p.x, p.y), want = roofMode === "off" || roofMode === "auto" && (auto || sel?.b === b.id || inside(focus)) ? 1 : 0; b.open = buildingsOpen[b.id] = (buildingsOpen[b.id] ?? want) + (want - (buildingsOpen[b.id] ?? want)) * Math.min(1, dt * 7); if (Math.abs(b.open - want) < .01) b.open = buildingsOpen[b.id] = want; }
  const inB = (x, y) => B.find(b => within(b, x, y, .2)), list = [];
  const seen = (x, y, m = 0) => x > x0 - m && x < x1 + m && y > y0 && y < y1 + m;
  for (const k in s.floor) { const [x, y] = k.split(",").map(Number); if (seen(x, y)) ctx.drawImage(block(s.floor[k], "floor", (x * 7 + y * 3) % 5), sx(x), sy(y)); }
  for (let i = map.fields.length; i < M.fields.length; i++) { const f = M.fields[i]; if (s.f[i] === undefined || !seen(f.x, f.y)) continue; const X = sx(f.x), Y = sy(f.y); if (s.f[i] === 5) { ctx.fillStyle = "#7a553040"; ctx.fillRect(X, Y, z, z); continue; } ctx.fillStyle = "#9a6a42"; ctx.fillRect(X, Y, z, z); ctx.fillStyle = "#7a4f3a"; for (let k = 4; k < z; k += 5) ctx.fillRect(X, Y + k, z, 1); ctx.fillStyle = "#b08050"; for (let k = 0; k < z; k += 5) ctx.fillRect(X, Y + k, z, 1); }
  for (let i = 0; i < M.fields.length; i++) { const f = M.fields[i]; if (s.f[i] && s.f[i] < 5 && seen(f.x, f.y)) list.push([f.y + .9, () => draw(ctx, `${f.crop} ${s.f[i]}`, sx(f.x + .5), sy(f.y + .95), z)]); }
  // trees turn see-through when someone is behind or under them, around whoever you follow, and under the pointer
  const here = moves.look(M, events, t, p => isAlive(p, t) ? at(p.id, t, s.c) : null).ats, folk = Z > 9 ? [...here.values()].filter(a => seen(a.x, a.y)) : [], clearing = o => {
    if (!TREES.has(o.k)) return 1; let c = 1; if (focus) c = Math.min(c, Math.max(.07, (Math.hypot(o.x - focus.x, o.y - 1.5 - focus.y) - 5) / 5)); if (under && Z > 9) c = Math.min(c, Math.max(.12, (Math.hypot(o.x - under[0], o.y - 1.6 - under[1]) - 1.5) / 2.5));
    for (const a of folk) if (a.y < o.y + .1 && a.y > o.y - 3 && Math.abs(a.x - o.x) < 1.6) c = Math.min(c, .2); return Math.min(1, c); };
  map.objects.forEach((o, i) => { if (!seen(o.x, o.y, 2)) return; const n = objectName(o, i, s, se, look); if (!n) return; const alpha = n === "tree stump" ? 1 : clearing(o); list.push([/mosaic|road|stairway/.test(n) ? o.y - 3 : o.y, () => { shadow(o.x, o.y, shadowOf(n), alpha); draw(ctx, n, sx(o.x), sy(o.y), z, { alpha, v: i, flip: i % 2 === 1 && !RUIN.has(n) }); }]); });
  const table = { "woven rug seen from above": -9, bench: .1 };
  for (const it of M.items) { if (it.from > t || !seen(it.x, it.y, 2)) continue; const b = inB(it.x + .5, it.y + .5); list.push([it.y + (table[it.k] ?? it.d - .12), () => { if (b && b.open < .05 && b.roofed) return; shadow(it.x + it.w / 2, it.y + it.d, shadowOf(it.k)); draw(ctx, it.k, sx(it.x + it.w / 2), sy(it.y + it.d - .04), z, { f: performance.now() / 170 + it.x | 0 }); if (it.k === "campfire" || /hearth/.test(it.k)) smoke(it.x + it.w / 2, it.y - (b ? 2 : .8)); }]); }
  // walls: the front of a house drops low when its roof is lifted, so you can see in
  for (const b of B) b.roofed = false;
  for (const k in s.roof) { const [x, y] = k.split(",").map(Number), b = B.find(b => within(b, x + .5, y + .5)); if (b) { b.roofed = true; } }
  for (const k in s.wall) {
    const [x, y] = k.split(",").map(Number); if (!seen(x, y, 1)) continue; const [mat, kind] = s.wall[k].split(":"), b = B.find(b => within(b, x + .5, y + .5)), low = (x, y) => b && (b.parts ? within(b, x + .5, y + .5) && (!within(b, x + .5, y + 1.5) || within(b, x + .5, y - .5) && !s.wall[`${x},${y - 1}`]) : y === b.y + b.d - 1);
    if (mat === "fence") { list.push([y + .8, () => fence(x, y, kind, s.wall)]); continue; }
    list.push([y + .98, () => {
      const front = low(x, y), open = b ? b.roofed ? b.open : 1 : 1, h = front ? WALL - (WALL - .12) * open : WALL, X = sx(x), base = sy(y + 1), v = (x * 5 + y) % 6, south = s.wall[`${x},${y + 1}`], hz = h * z;
      const lone = (dx, dy) => !s.wall[`${x + dx},${y + dy}`], edge = (Y, h) => { ctx.fillStyle = INK; if (lone(-1, 0)) ctx.fillRect(X - 1, Y, 1, h); if (lone(1, 0)) ctx.fillRect(X + z, Y, 1, h); };
      if (kind === "door") { // an opening you can walk through
        if (open < .98) { const fh = Math.round(hz), c = doorPic(); if (fh) ctx.drawImage(c, 0, 0, z, fh, X, base - fh, z, fh); }
        else { ctx.fillStyle = "#b98f58"; ctx.fillRect(X + 2, base - z, z - 4, z); ctx.fillStyle = "#7a4a30"; ctx.fillRect(X, base - 5, 2, 5); ctx.fillRect(X + z - 2, base - 5, 2, 5); ctx.fillStyle = INK; ctx.fillRect(X, base, 2, 1); ctx.fillRect(X + z - 2, base, 2, 1); }
        return;
      }
      const fh = Math.round(hz); if (fh && (!south || front || low(x, y + 1) && open > .02)) { ctx.drawImage(block(mat, "face", v), 0, 0, z, fh, X, base - fh, z, fh); edge(base - fh, fh); if (!south) { ctx.fillStyle = INK; ctx.fillRect(X, base, z, 1); } }
      ctx.drawImage(block(mat, "top"), X, base - fh - z); edge(base - fh - z, z); if (lone(0, -1)) { ctx.fillStyle = INK; ctx.fillRect(X, base - fh - z - 1, z, 1); }
      if (kind === "window" && h > 1.6) ctx.drawImage(windowPic(), X + 2, base - fh + 6);
    }]);
  }
  for (const b of B) if (b.roofed && seen(b.x + b.w / 2, b.y + b.d / 2, 9)) for (const [i, [x, y, w, d]] of (b.parts || [[b.x, b.y, b.w, b.d]]).entries()) list.push([y + d + .02, () => roof({ x, y, w, d, id: `${b.id}.${i}`, open: b.open }, s)]);
  for (const a of M.animals) { if (a.died != null && t >= a.died || a.born && t < a.born) continue; const p = at(a.id, t, s.c); if (!p || !seen(p.x, p.y) || unseen?.(p)) continue; list.push([p.y, () => { shadow(p.x, p.y, shadowOf(a.k)); draw(ctx, a.k, sx(p.x), sy(p.y), z, { f: p.act === "walk" ? Math.floor(p.dist * 3.2) : 0, flip: p.dx !== undefined ? p.dx < 0 : hash(p.leg, a.id.length) > .5 }); }]); }
  const beds = []; for (const q of mind.lyingAt(t)) if (seen(q[1], q[2])) list.push([q[2] - .3, () => dropped(q)]); for (const [, , , , , q] of mind.remainsAt(t)) if (q && seen(q[0], q[1])) list.push([q[1] - .4, () => hole(q)]);
  const indoors = q => { const b = inB(q.x, q.y); return b && b.roofed && b.open < .05; }, how = { moving: speed <= 10 && (playing || !!live), gate: gateBy, blocked: (x, y) => { const w = s.wall[`${Math.floor(x)},${Math.floor(y)}`]; return !!w && !/door/.test(w); } };
  for (const p of M.people) {
    if (p.died != null && t >= p.died) { const f = fallen(p, s.c); if (f && seen(f.x, f.y) && !unseen?.(f) && !indoors(f) && ageOf(p, p.died) >= 1) list.push([f.y + (f.how === "carried" ? .05 : -.1), () => body(p, f)]); continue; }
    const a = here.get(p.id); if (!a || !seen(a.x, a.y, 1) || unseen?.(a)) continue; const age = ageOf(p, t); if (indoors(a) || age < 1) continue;
    const b = moves.bodyOf(p.id, t), m = moves.pose(p.id, a, b, how), d = moves.step(p.id, a, m, how, dt);
    list.push([a.y + d.y + (a.act === "sleep" ? 1 : m?.view === "lie" ? -.1 : 0), () => p.race === "beast" ? monster(p, a, b, m) : person(p, a, age, z, b, m, d)]);
  }
  if (Z > 9 && speed <= 60) blood(s, q => seen(q.x, q.y) && !unseen?.(q) && !indoors(q));
  for (const r of mind.movesAt(t)) if (seen(...r.from) && !unseen?.({ x: r.from[0], y: r.from[1] })) threat(r);
  list.sort((a, b) => a[0] - b[0]); for (const [, f] of list) f(); for (const r of mind.shotsAt(t)) arrow(r); for (const f of over.splice(0)) f(); if (how.moving) smash();
  const put = []; for (const [X, y, b, h] of bars.splice(0).sort((a, b) => b[1] - a[1])) { let Y = y; for (let i = 0; i < 5 && put.some(q => Math.abs(q[0] - X) < 19 && Math.abs(q[1] - Y) < 5); i++) Y -= 5; put.push([X, Y]); h[2] -= (y - Y + 6) / Q; health(X, Y, b); } // bars in a crowd are stacked
  if (speed <= 10) weather(s.day);
}
// What people designed can have any shape, and nobody is inside a fence or a bridge.
function within(b, x, y, m = 0) { return b.parts ? b.parts.some(([i, j, w, d]) => x > i + m && x < i + w - m && y > j + m && y < j + d) : x > b.x + m && x < b.x + b.w - m && y > b.y + m && y < b.y + b.d; }
function shadow(x, y, r, alpha = 1) { if (!r) return; ctx.fillStyle = `rgba(38,24,54,${.24 * alpha})`; const X = Math.round(sx(x)), Y = Math.round(sy(y)), h = Math.max(1, Math.round(r / 4.5)); for (let j = -h; j <= h; j++) { const w = Math.round(r * Math.sqrt(1 - j * j / (h * h + h + .5))); ctx.fillRect(X - w, Y + j, w * 2, 1); } }
function ring(x, y, r) { ctx.fillStyle = "#ffd98a"; const X = Math.round(sx(x)), Y = Math.round(sy(y)); for (let a = 0; a < 48; a++) ctx.fillRect(X + Math.round(Math.cos(a / 48 * 6.283) * r), Y + Math.round(Math.sin(a / 48 * 6.283) * r * .42), 1, 1); }
// Debug: everybody's way to where they are heading, with what they mean to do there.
const TRAIL = ["#ffd45e", "#7ee0ff", "#ff9ac1", "#a8f07a", "#ffa04e", "#c9a6ff", "#6ff0c8", "#ff7a6b"], colourOf = id => TRAIL[(+id.slice(1) || 0) % TRAIL.length];
// In a test case everybody has a name and what they are doing written under them.
const scene = params.has("scene"); let inner = false; // inner: a test case with debugging on, so clicking somebody shows what goes on inside them
function labels(s) {
  ctx.textAlign = "center"; const put = [];
  for (const p of M.people) {
    const dead = p.died != null && t >= p.died && fallen(p, s.c), a = dead || isAlive(p, t) && at(p.id, t, s.c); if (!a) continue; if (dead?.how === "carried") continue; const l = a.L?.[a.leg], why = dead ? dead.how === "grave" ? "Buried here" : "Dead" : a.act === "walk" || /^(Standing about|Sitting down for a rest)$/.test(l?.[4]) ? "" : l?.[4] || "", d = dead ? { x: 0, y: 0 } : moves.stepOf(p.id), X = sx(a.x + d.x); let Y = sy(a.y + d.y) + 15; if (X < 0 || X > W || Y < 0 || Y > H) continue;
    ctx.font = "600 13px Avenir Next, sans-serif"; const wide = Math.max(ctx.measureText(p.name).width, ctx.measureText(why).width) + 12, tall = why ? 34 : 18;
    for (const b of put.sort((c, d) => c[1] - d[1])) if (X - wide / 2 < b[0] + b[2] && b[0] < X + wide / 2 && Y - 13 < b[1] + b[3] && b[1] < Y - 13 + tall) Y = b[1] + b[3] + 14; put.push([X - wide / 2, Y - 13, wide, tall]);
    ctx.fillStyle = "#1d211ccc"; ctx.fillRect(X - wide / 2, Y - 13, wide, tall); ctx.fillStyle = "#fff"; ctx.fillText(p.name, X, Y); ctx.font = "500 12px Avenir Next, sans-serif"; ctx.fillStyle = "#d8d2bd"; if (why) ctx.fillText(why, X, Y + 15);
  }
}
function trails(s) {
  const px = Math.max(1.5, Math.min(3, cam.z / Q)), ends = [];
  for (const p of M.people) {
    if (!isAlive(p, t) || onlyWho && p.id !== onlyWho) continue; const a = at(p.id, t, s.c), l = a?.act === "walk" && a.L?.[a.leg]; if (!l || l[2] !== "walk") continue; const q = l[3], ex = q.at(-2), ey = q.at(-1); if (Math.hypot(ex - a.x, ey - a.y) < .6) continue;
    const c = colourOf(p.id); let gone = 0; // how far along the way this corner lies. Only what is still ahead is drawn, in steps that stay where they are on the ground
    for (let i = 0; i + 3 < q.length; i += 2) { const dx = q[i + 2] - q[i], dy = q[i + 3] - q[i + 1], d = Math.hypot(dx, dy); if (d) for (let k = Math.ceil(gone / .45) * .45; k < gone + d; k += .45) if (k > a.dist + .3) { const X = Math.round(sx(q[i] + dx * (k - gone) / d) - px), Y = Math.round(sy(q[i + 1] + dy * (k - gone) / d) - px); ctx.fillStyle = "#1d211c88"; ctx.fillRect(X, Y + px, px * 2, px * 2); ctx.fillStyle = c; ctx.fillRect(X, Y, px * 2, px * 2); } gone += d; }
    const n = a.L[a.leg + 1], why = n?.[4] && n[2] !== "walk" ? n[4] : l[4]; let e = ends.find(e => Math.hypot(e.x - ex, e.y - ey) < 1.5); if (!e) ends.push(e = { x: ex, y: ey, rows: [] }); e.rows.push([c, p.name, why || "Walking"]);
  }
  const put = []; ctx.font = "600 12px Avenir Next, sans-serif"; ctx.textAlign = "left";
  for (const e of ends.sort((a, b) => a.y - b.y)) {
    const X = Math.round(sx(e.x)), Y = Math.round(sy(e.y)); for (const [w, c] of [[4, INK], [3, e.rows[0][0]]]) { ctx.fillStyle = c; for (let i = -w; i <= w; i++) for (const j of [i, -i]) ctx.fillRect(X + (Math.max(-3, Math.min(3, i)) - .5) * px - (w - 3) * px / 2, Y + (Math.max(-3, Math.min(3, j)) - .5) * px - (w - 3) * px / 2, px * (w - 2), px * (w - 2)); }
    if (cam.z < 14) continue; const rows = e.rows.slice(0, 5).map(([c, n, w]) => [c, n, w]); if (e.rows.length > 5) rows.push(["#fff", `and ${e.rows.length - 5} more`, ""]); const wide = Math.max(...rows.map(([, n, w]) => ctx.measureText(n + (w ? ": " + w : "")).width)) + 14, tall = rows.length * 16 + 6, x0 = Math.min(W - wide - 4, X + 5 * px); let y0 = Y - tall / 2;
    if (X < 0 || X > W || Y < 0 || Y > H) continue; // the line alone shows that somebody is leaving the picture
    for (const b of put) if (x0 < b[0] + b[2] && b[0] < x0 + wide && y0 < b[1] + b[3] + 2 && b[1] < y0 + tall + 2) y0 = b[1] + b[3] + 2; put.push([x0, y0, wide, tall]); ctx.fillStyle = "#1d211cd0"; ctx.fillRect(x0, y0, wide, tall); rows.forEach(([c, n, w], i) => { ctx.fillStyle = c; ctx.fillText(n, x0 + 7, y0 + 15 + i * 16); ctx.fillStyle = "#f2efe4"; if (w) ctx.fillText(": " + w, x0 + 7 + ctx.measureText(n).width, y0 + 15 + i * 16); });
  }
}
const root = (p, i) => { for (let n = 0; n < 9; n++) { const up = M.byId[p.parents?.[i]] || M.byId[p.parents?.[0]]; if (!up) break; p = up; } return p.id; }; // whose skin or hair somebody inherited
// ---- wounds, bodies and blows --------------------------------------------------------------------------------------
const over = [], bars = []; // drawn on top of everybody: blows landing, splinters, and health bars
const dab = (x, y, w, h, c) => { ctx.fillStyle = c; ctx.fillRect(Math.round(x), Math.round(y), w, h); };
const gateBy = (x, y) => { let best = null, far = 6; for (const b of M.buildings) if (b.door && !(b.from > t)) { const d = Math.hypot(b.door[0] + 1 - x, b.door[1] + .5 - y) - (b.form === "castle" ? 3 : 0); if (d < far) { far = d; best = { x: b.door[0] + 1, y: b.door[1] + .5 }; } } return best; };
const room = (x, y) => { const w = i => S.wall[`${Math.floor(x + i)},${Math.floor(y)}`]; return w(1) && !w(-1) ? -.5 : w(-1) && !w(1) ? .5 : 0; }; // somebody lying next to a wall lies clear of it
function fallen(p, c) { // where a dead body is now: where they fell, where it was laid down, on somebody's shoulder or in its grave. Older recordings don't say, so there it fades after half a day
  const r = mind.remainsAt(t).find(q => q[0] === p.id); if (!r && t > p.died + moves.LINGER) return null;
  if (!p.fell) {
    const n = Math.floor(p.died / M.chunkHours), got = live ? c : chunks.get(n), a = got && at(p.id, Math.max(0, p.died - .001), got), bed = a?.act === "sleep" && !/ground/.test(a.why || "");
    if (a) p.fell = { x: a.x + (bed ? 0 : room(a.x, a.y)), y: a.y, bed, slain: events.some(e => Math.abs(e.t - p.died) < .02 && e.who?.includes(p.id) && / kills | bleeds to death/.test(e.text)) };
  }
  if (!r) return p.fell || null; const [, x, y, how, by] = r;
  if (how === "carried") { const a = at(by, t, c); return a ? { x: a.x, y: a.y, how, flip: a.dx < 0 } : null; }
  return how === "lies" && p.fell && Math.hypot(p.fell.x - x, p.fell.y - y) < 1.5 ? { ...p.fell, how } : { x, y, how };
}
function body(p, f) {
  if (f.how === "grave") return grave(p, f);
  if (p.race === "beast") return monster(p, f, null, null, f.how ? 1 : Math.min(1, p.died + moves.LINGER - t));
  const age = ageOf(p, p.died), old = t - p.died, X = sx(f.x), Y = sy(f.y), left = f.how ? 1 : Math.min(1, p.died + moves.LINGER - t); // without word of it, it fades over the last hour
  if (f.how && old > 240) { draw(ctx, "fallen soldier", X, Y - (f.how === "carried" ? 24 : 0), cam.z, {}); hits.push([p, f, f.y - .9, { w: 1.6 }]); return; }
  const o = wearing(p, age, mind.packOf(p.id, t), f.bed, { hurt: f.slain ? 3 : 0, key: "dead" }); ctx.globalAlpha = left;
  if (f.bed) { const c = figure(o, "front", 0, ""); stamp(ctx, c, X, sy(f.y + .85), 1, false, left); hits.push([p, f, f.y + .85 - c.tall / Q, { w: 1 }]); ctx.globalAlpha = 1; return; }
  const c = figure(o, "lie", 0, "dead"); if (f.how === "carried") { stamp(ctx, c, X, Y - 20, 1, f.flip, 1); ctx.globalAlpha = 1; return; }
  if (f.slain) { const r = 6 + Math.min(5, old * 14); for (let j = -4; j <= 4; j++) { const w = Math.round(r * 1.35 * Math.sqrt(Math.max(0, 1 - j * j / 20)) + hash(j + 9, p.id.length) * 2); dab(X - w - 2, Y - 5 + j, w * 2, 1, j > 2 ? "#5e1626" : "#7e1a2c"); } }
  shadow(f.x, f.y - .2, 13, .7); stamp(ctx, c, X, Y + 2, 1, hash(p.id.charCodeAt(1), 3) > .5, left); ctx.globalAlpha = 1; hits.push([p, f, f.y - .9, { w: c.wide / Q }]);
  if (f.how && old > 24) for (let i = 0; i < 4; i++) { const k = performance.now() / 300 + i * 1.7; dab(X + Math.round(Math.cos(k * 1.3) * 9), Y - 12 + Math.round(Math.sin(k * 1.9 + i) * 5), 1, 1, INK); } // flies
}
function grave(p, f) { // a mound with a wooden marker. Goblins only get the mound
  const X = Math.round(sx(f.x)), Y = Math.round(sy(f.y)), goblin = !isFolk(p);
  for (let j = 0; j < 9; j++) { const w = Math.round(15 * Math.sqrt(1 - ((j - 5) / 6.2) ** 2)); dab(X - w - 1, Y - 8 + j, w * 2 + 2, 1, INK); dab(X - w, Y - 8 + j, w * 2, 1, j < 3 ? "#a9794e" : j < 6 ? "#8a5d3b" : "#6d472e"); }
  for (let i = 0; i < 7; i++) dab(X - 11 + Math.floor(hash(i, p.id.length + 2) * 22), Y - 6 + Math.floor(hash(i, 5) * 5), 2, 1, i % 2 ? "#c2935f" : "#5a3a26");
  if (!goblin) { dab(X - 2, Y - 25, 5, 19, INK); dab(X - 7, Y - 21, 15, 5, INK); dab(X - 1, Y - 24, 3, 18, "#b98f58"); dab(X - 6, Y - 20, 13, 3, "#c98d52"); dab(X + 1, Y - 24, 1, 18, "#7a4a30"); }
  hits.push([p, f, f.y - 1.6, { w: 1.6 }]);
}
function hole([x, y]) { const X = Math.round(sx(x)), Y = Math.round(sy(y)); dab(X - 15, Y - 9, 30, 11, INK); dab(X - 14, Y - 8, 28, 9, "#6d472e"); dab(X - 12, Y - 6, 24, 6, "#3a2418"); for (let i = 0; i < 5; i++) dab(X + 13 + i % 3 * 3, Y - 6 + i, 4, 3, i % 2 ? "#a9794e" : "#8a5d3b"); } // a grave that is being dug
function blood(s, shown) { // on the ground: where wounds were given, and a trail behind whoever is still bleeding
  for (const r of moves.spilled(t)) { r.at ||= at(r.who, r.t, s.c); if (!r.at || !shown(r.at)) continue; const X = sx(r.at.x), Y = sy(r.at.y), n = Math.min(9, 2 + r.lost / 6), old = t - r.t > 1.5; ctx.globalAlpha = Math.max(.15, 1 - (t - r.t) / 6); for (let i = 0; i < n; i++) dab(X + (hash(i, r.lost) - .5) * 22, Y + (hash(i + 20, r.lost) - .5) * 9, 1 + i % 3, 1 + i % 2, old ? "#6a1a2a" : "#8e1e2c"); }
  ctx.globalAlpha = 1; for (const p of M.people) { if (!isAlive(p, t) || p.id === live?.me) continue; const b = moves.bodyOf(p.id, t); if (!b.bleed) continue; for (let i = 0, k = Math.floor(t / .03); i < 14; i++, k--) { if (k * .03 < b.t - .5 || !moves.bodyOf(p.id, k * .03).bleed) break; const a = at(p.id, k * .03, s.c); if (a?.act === "walk" && shown(a)) dab(sx(a.x) + (hash(k, 5) - .5) * 5, sy(a.y) + (hash(k, 6) - .5) * 3, 1 + k % 2, 1, "#8e1e2c"); } }
}
function burst(x, y, k, c = "#fff6df") { const r = 2 + k * 6; for (let i = 0; i < 8; i++) { const u = Math.cos(i * .785 + .3), v = Math.sin(i * .785 + .3); for (let j = r * .45; j < r; j++) dab(x + u * j, y + v * j, 1, 1, j > r * .75 ? c : "#ffd45e"); } } // a blow landing
function chips(x, y, k, seed, n = 7, far = 12) { for (let i = 0; i < n; i++) { const u = (hash(i, seed) - .5) * 2 * far, v = 6 + hash(i, seed + 1) * far * .8; dab(x + u * k, y - v * k * 2 + 24 * k * k, 1 + i % 3, 1 + i % 2, ["#c98d52", "#8a5a34", "#f0c07a"][i % 3]); } }
function smash() { // a gate giving way
  for (const e of events) { if (e.t > t) break; if (t - e.t < .12 && e.at && /breaks down the gate/.test(e.text)) { const k = (t - e.t) / .12, X = sx(e.at[0]), Y = sy(e.at[1]); chips(X, Y, k, 7, 26, 34); for (let i = 0; i < 6; i++) { const r = Math.round(3 + k * 6), u = X + (i - 2.5) * 8 * (1 + k), v = Y - 4 - hash(i, 3) * 8 * k; ctx.fillStyle = `rgba(214,196,164,${.6 * (1 - k)})`; for (let j = -r; j <= r; j++) { const w = Math.round(Math.sqrt(r * r - j * j)); ctx.fillRect(Math.round(u) - w, Math.round(v) + j, w * 2, 1); } } } }
}
function health(X, Y, b) { // how much is left, with a drop beside it while they are losing blood
  const n = Math.max(b.hp > 0 ? 1 : 0, Math.round(b.hp / 100 * 14)), c = b.hp < 30 ? "#e0483a" : b.hp < 55 ? "#f0923a" : b.hp < 75 ? "#f2c94e" : "#7fc24e"; X = Math.round(X) - 8; Y = Math.round(Y); dab(X, Y, 16, 4, INK); dab(X + 1, Y + 1, 14, 2, "#5a3640"); dab(X + 1, Y + 1, n, 2, c); dab(X + 1, Y + 1, n, 1, "#ffffff55");
  if (b.bleed) { dab(X + 17, Y - 1, 3, 5, INK); dab(X + 18, Y - 1, 1, 1, "#e0483a"); dab(X + 17, Y, 3, 3, "#e0483a"); dab(X + 17, Y + 1, 1, 1, "#ffb0a0"); }
}
const looked = new Map();
function wearing(p, age, bag, asleep, x = {}) {
  const role = roleOf(p, t), wood = bag?.wood > 0, key = `${p.id}|${age}|${role}|${bag?.bag}|${wood}|${asleep}|${bag?.arms}|${bag?.side}|${x.hurt || 0}${x.tied ? "t" : ""}${x.bandage ? "b" : ""}${x.key || ""}`; let o = looked.get(key); if (o) return o; if (looked.size > 4000) looked.clear();
  o = looksOf({ id: p.id, kin: [root(p, 0), root(p, 1)], race: p.race || "human", sex: p.sex, age, grown: grownAt(p), old: p.old, role, bag: bag ? bag.bag : role === "trader" || role === "traveller" ? "backpack" : null, logs: wood, asleep, step: true, arms: bag?.arms, side: bag?.side, hurt: x.hurt, tied: x.tied, bandage: x.bandage }); looked.set(key, o); return o;
}
const POSE = { slam: [4, 5], sweep: [4, 5], howl: [6, 6], stampede: [1, 1] }; // the giant while it gets ready, and while it does it
function monster(p, a, how, m, left = 1) { // a wild animal: on its feet, or on its back once it is down or dead
  const ready = how && mind.movesAt(t).find(r => r.who === p.id && t < r.until), down = !how || m?.view === "lie" || a.act === "sleep", beat = performance.now(), run = a.act === "walk"; let x = a.x, flip = run && a.dx ? a.dx < 0 : hash(p.id.charCodeAt(1), 3) > .5;
  if (ready) { flip = ready.to[0] < ready.from[0]; x += Math.round(Math.sin(beat / 30)) / Q; } else if (how && !run && !down) { const l = mind.lastMove(p.id, t); if (l) flip = l.to[0] < l.from[0]; }
  if (m?.hit) x += Math.round(Math.sin(beat / 28) * 1.4) / Q; const did = how && mind.lastMove(p.id, t), now = did && t - did.until < .09 && p.role === "giant" && !down && POSE[did.do];
  const c = thing(p.role, 0, now ? now[ready ? 0 : 1] : run ? Math.floor(a.dist * (p.role === "giant" ? 1.1 : 3.2)) % 4 : ready ? Math.floor(beat / 130) % 2 : 0); if (!c) return; const X = Math.round(sx(x)), Y = Math.round(sy(a.y)), up = a.how === "carried" ? 20 : 0;
  if (!up) shadow(x, a.y, c.wide * .38); if (sel?.p === p.id) ring(x, a.y, c.wide * .45); ctx.save(); ctx.globalAlpha = left; ctx.translate(X, Y - up); ctx.scale(flip ? -1 : 1, down ? -1 : 1); ctx.drawImage(c.c, -Math.round(c.ax), down ? 0 : -c.ay); ctx.restore();
  if (ready) for (let i = 0; i < 4; i++) { const k = (beat / 420 + i * .25) % 1; dab(X + (flip ? 1 : -1) * (6 + k * 12), Y - k * 7 - hash(i, 2) * 3, 2, 1, "#cdbb93"); }
  if (m?.hit && !m.hit.miss && m.hit.k < .7) { const k = m.hit.k / .7; over.push(() => burst(X, Y - 8, k)); }
  const top = a.y - c.tall / Q, h = [p, { ...a, x }, top, { w: c.wide / Q }]; hits.push(h); if (how && moves.showsBar(p.id, how)) bars.push([X, sy(top) - 7, how, h]);
}
function threat(r) { // the ground a monster is about to run over or strike at
  if (!r.wide) return; // it only calls
  if (Math.hypot(r.to[0] - r.from[0], r.to[1] - r.from[1]) < .1) { const k = Math.min(1, (t - r.t) / Math.max(.01, r.until - r.t)); ctx.beginPath(); ctx.arc(sx(r.from[0]), sy(r.from[1]), r.wide * Q, 0, 7); ctx.fillStyle = `rgba(196,64,44,${.1 + .16 * k})`; ctx.fill(); ctx.strokeStyle = `rgba(120,30,30,${.25 + .3 * k})`; ctx.lineWidth = 1; ctx.stroke(); return; } // all around it
  const [x0, y0] = r.from, [x1, y1] = r.to, d = Math.hypot(x1 - x0, y1 - y0) || 1, k = Math.min(1, (t - r.t) / Math.max(.01, r.until - r.t)), u = (x1 - x0) / d, v = (y1 - y0) / d, w = r.wide;
  ctx.beginPath(); for (const [a, b] of [[0, -w], [d, -w], [d, w], [0, w]]) ctx.lineTo(sx(x0 + u * a - v * b), sy(y0 + v * a + u * b)); ctx.closePath(); ctx.fillStyle = `rgba(196,64,44,${.1 + .16 * k})`; ctx.fill(); ctx.strokeStyle = `rgba(120,30,30,${.25 + .3 * k})`; ctx.lineWidth = 1; ctx.stroke();
}
function person(p, a, age, z, how, m, d) {
  let view = "front", flip = false, y = a.y + d.y, f = 0, x = a.x + d.x, act = "", bad = moves.level(how); const beat = performance.now(), nods = Math.sin(beat / 170) > .3 ? 1 / Q : 0;
  if (m?.view) { ({ view, act = "", f = 0, flip = false } = m); if (m.nod && nods && a.act === "talk") y -= nods; if (view === "lie") x += room(a.x, a.y); if (m.shake || m.hit) x += Math.round(Math.sin(beat / 28 + p.id.charCodeAt(1)) * 1.2) / Q; }
  else if (a.act === "walk") { if (Math.abs(a.dx) > Math.abs(a.dy) * .8) { view = "side"; flip = a.dx < 0; } else view = a.dy < 0 ? "back" : "front"; if (speed <= 10) f = Math.floor(a.dist * 2.6) % 4; if (bad > 2 && speed <= 10) { f = [0, 1, 0, 0][f]; x += Math.round(Math.sin(a.dist * 2.1) * 2) / Q; if (f) y += 1 / Q; } }
  else if (a.act === "sleep") y = a.y + .85;
  else if (WORK.has(a.act)) { view = "work"; flip = hash(p.id.length * 7 + a.leg, 5) > .5; f = playing && speed <= 10 || live ? Math.floor(beat / (a.act === "fish" ? 900 : 420) + p.id.charCodeAt(1) * .37) % 2 : 0; }
  else if (live && live.facing(p.id, a, s => at(s, t, S.c)) !== null) { view = "side"; flip = live.facing(p.id, a, s => at(s, t, S.c)); if (live.speaking === p.id) y -= nods; }
  else if (a.act === "talk" && mind.talkAt(t, p.id)[0]) { const k = mind.talkAt(t, p.id)[0], q = k.who.find(i => i !== p.id), o = at(q, t, S.c); view = "side"; flip = !!o && o.x < a.x; if (k.lines[mind.lineAt(k, t)].who === p.id && playing) y -= nods; }
  else if (a.act === "eat" || a.act === "talk") view = hash(a.leg, p.id.charCodeAt(1)) > .5 ? "front" : "side", flip = a.x > 78.5;
  else if (a.act === "play" && speed <= 10) y -= Math.round(Math.abs(Math.sin(t * 25)) * 3) / Q;
  const c = figure(wearing(p, age, mind.packOf(p.id, t), a.act === "sleep" && view !== "lie", { hurt: bad, tied: m?.tied, bandage: how.bound }), view, f, act || (view === "work" ? a.act : ""));
  if (a.act !== "sleep" || view === "lie") shadow(x, a.y + d.y - (view === "lie" ? .2 : 0), view === "lie" ? 13 : 7); if (sel?.p === p.id || live?.me === p.id) ring(x, a.y + d.y, view === "lie" ? 15 : 10);
  if (roleOf(p, t) === "god") for (let k = 3; k; k--) { ctx.fillStyle = "#fff0b01c"; const r = k * 6; for (let j = -r; j <= r; j++) { const w = Math.round(Math.sqrt(r * r - j * j)); ctx.fillRect(Math.round(sx(a.x)) - w, Math.round(sy(a.y)) - 10 + j, w * 2, 1); } }
  if (view === "lie") flip = hash(p.id.charCodeAt(1), 3) > .5; stamp(ctx, c, sx(x), sy(y) + (view === "lie" ? 2 : 0), 1, flip); const top = y - c.tall / Q, bar = moves.showsBar(p.id, how);
  if (how.bleed && speed <= 10 && view !== "lie") for (let i = 0; i < 2; i++) { const k = (beat / 900 + i * .5 + p.id.length * .3) % 1; dab(sx(x) + (i ? 3 : -3), sy(y) - 10 + k * k * 10, 1, 2, "#b3202c"); }
  if (m?.dust) for (let i = 0; i < 4; i++) { const k = (beat / 700 + i * .25) % 1; dab(sx(x) + (flip ? -1 : 1) * (9 + hash(i, 4) * 5 * k), sy(y) - k * 9 - 1, 2, 1, k < .6 ? "#cdbb93" : "#cdbb9380"); }
  if (m?.gate) { const g = m.gate, u = x + Math.max(-1, Math.min(1, g.x - x)), v = y - .6 + Math.max(-.7, Math.min(.7, g.y - y)); over.push(() => { burst(sx(u), sy(v), g.k); chips(sx(u), sy(v), g.k, g.n); }); }
  if (m?.hit && !m.hit.miss && m.hit.k < .7) { const k = m.hit.k / .7, u = sx(x) + (view === "lie" ? 0 : flip ? -4 : 4), v = sy(y) - (view === "lie" ? 7 : 11); over.push(() => { burst(u, v, k); if (how.hp < 75 || how.bleed) for (let i = 0; i < 5; i++) dab(u + (hash(i, 8) - .5) * 20 * k, v - 6 * k + 14 * k * k + (hash(i, 9) - .5) * 8, 1 + i % 2, 1 + i % 2, "#b3202c"); }); }
  const h = [p, { ...a, x, y }, top, { w: c.wide / Q }]; hits.push(h); if (bar) bars.push([sx(x), sy(top) - 7, how, h]);
}
// An arrow in flight takes less than a second. One that missed stays in the ground for a while.
function arrow(r) {
  const k = Math.min(1, (t - r.t) / .035); if (k === 1 && r.hit) return; const [x0, y0] = r.from, [x1, y1] = r.to, d = Math.hypot(x1 - x0, y1 - y0) || 1, x = x0 + (x1 - x0) * k, y = y0 + (y1 - y0) * k - Math.sin(k * Math.PI) * d * .06, px = Math.round(sx(x)), py = Math.round(sy(y - (k < 1 ? .7 : 0)));
  const n = k < 1 ? 9 : 5, ux = k < 1 ? (x1 - x0) / d : .4 * Math.sign(x1 - x0), uy = k < 1 ? (y1 - y0) / d : .9; for (let i = 0; i < n; i++) { ctx.fillStyle = i === 0 && k < 1 ? "#e8f0f6" : i > n - 3 ? "#fff6df" : "#5b3a2a"; ctx.fillRect(Math.round(px - ux * i), Math.round(py - uy * i), k < 1 ? 2 : 1, k < 1 ? 2 : 1); }
}
function dropped([k, x, y]) {
  const X = Math.round(sx(x)) - 5, Y = Math.round(sy(y)), r = (a, b, w, h, c) => { ctx.fillStyle = c; ctx.fillRect(X + a, Y + b, w, h); };
  if (k === "arrow") { r(3, -5, 3, 7, INK); r(4, -4, 1, 5, "#c98d52"); r(3, -5, 3, 2, "#f3ead0"); return; }
  if (k === "shield" || k === "armour") { r(1, -3, 8, 6, INK); r(2, -2, 6, 4, k === "shield" ? "#b34a3a" : "#b9c4d0"); return; }
  r(-1, -1, 13, 3, INK); r(0, 0, 11, 1, "#8a5a34"); if (k === "axe") { r(7, -4, 4, 5, INK); r(8, -3, 3, 4, "#b9c4d0"); } else if (k === "sword") r(3, 0, 8, 1, "#e8f0f6"); else if (k === "spear") r(9, 0, 3, 1, "#e8f0f6"); else if (k === "club") r(6, -1, 5, 2, "#8a5a34"); else if (k === "bow") r(1, 1, 9, 1, "#d9a45a");
}
function fence(x, y, kind, wall) { const X = sx(x), Y = Math.round(sy(y + .8)), side = wall[`${x},${y + 1}`] || wall[`${x},${y - 1}`], across = wall[`${x + 1},${y}`] || wall[`${x - 1},${y}`], bar = (a, b, w, h, c) => { ctx.fillStyle = INK; ctx.fillRect(a, b - 1, w, h + 2); ctx.fillStyle = c; ctx.fillRect(a, b, w, h); }, c = kind ? "#c98d52" : "#a8693c"; if (side && !(across && kind)) { bar(X + 7, Y - 18, 3, 18, c); } if (across) { bar(X, Y - 12, Q, 2, c); bar(X, Y - 6, Q, 2, c); } ctx.fillStyle = INK; ctx.fillRect(X + 5, Y - 16, 6, 17); ctx.fillStyle = "#7e4a30"; ctx.fillRect(X + 6, Y - 15, 4, 15); ctx.fillStyle = "#c08048"; ctx.fillRect(X + 6, Y - 15, 1, 15); ctx.fillRect(X + 6, Y - 15, 4, 1); }
const roofCache = {};
function roof(b, s) {
  const alpha = 1 - b.open; if (alpha < .02) return; const mat = s.roof[`${b.x},${b.y}`] || Object.entries(s.roof).find(([k]) => { const [x, y] = k.split(",").map(Number); return x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.d; })?.[1] || "thatch", R = 1.5, f = r => r + R + .1 - R * (1 - Math.abs(r - b.d / 2) / (b.d / 2)), snow = lookOf(t, s.day) === 4;
  const key = `${b.id},${S.v},${snow}`; let c = roofCache[b.id]; if (c?.key !== key) c = roofCache[b.id] = { key, o: roofPic(mat, b.w, b.d, (i, r) => s.roof[`${b.x + i},${b.y + r}`], f, b.d + R + 1, snow) };
  ctx.globalAlpha = alpha; ctx.drawImage(c.o, sx(b.x) - 9, Math.round(sy(b.y - WALL - R - .1)) - 1); ctx.globalAlpha = 1;
}
const puffs = (x, y, k) => { const a = (performance.now() / 2600 + k / 3) % 1; ctx.fillStyle = `rgba(236,234,240,${.4 * (1 - a)})`; const r = Math.round(2 + a * 5), X = Math.round(sx(x + Math.sin(a * 5 + k) * .3)), Y = Math.round(sy(y - a * 3)); for (let j = -r; j <= r; j++) { const w = Math.round(Math.sqrt(r * r - j * j)); ctx.fillRect(X - w, Y + j, w * 2, 1); } };
function smoke(x, y) { if (cam.z > 9 && speed <= 30) for (let k = 0; k < 3; k++) puffs(x, y, k); }
const night = () => { if (speed > 30 || nightless(t)) return 0; const h = t % 24, w = season(t) === 3 ? 1.3 : 0; return Math.max(0, Math.min(1, h < 12 ? (6.6 + w - h) / 1.8 : (h - (19 - w)) / 1.8)); };
let shadeCv = null;
function light(s) {
  const n = night(); if (n <= 0) return; const q = 4, w = Math.ceil(W / q), h = Math.ceil(H / q); if (!shadeCv || shadeCv.width !== w || shadeCv.height !== h) shadeCv = new OffscreenCanvas(w, h);
  const g = shadeCv.getContext("2d"); g.globalCompositeOperation = "source-over"; g.clearRect(0, 0, w, h); g.fillStyle = `rgba(16,22,58,${.62 * n})`; g.fillRect(0, 0, w, h); g.globalCompositeOperation = "destination-out";
  for (const it of M.items) { const fire = it.k === "campfire", hearth = /hearth/.test(it.k); if (!fire && !hearth || it.from > t) continue; const b = hearth && M.buildings.find(b => it.x > b.x && it.x < b.x + b.w && it.y > b.y && it.y < b.y + b.d); if (b && b.open < .3) continue; const r = (fire ? 8 : 5.5) * cam.z / q * (1 + Math.sin(performance.now() / 130 + it.x) * .02), X = sx(it.x + it.w / 2) / q, Y = sy(it.y + .5) / q, gr = g.createRadialGradient(X, Y, 0, X, Y, r); gr.addColorStop(0, "rgba(0,0,0,.95)"); gr.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = gr; g.fillRect(X - r, Y - r, r * 2, r * 2); }
  ctx.imageSmoothingEnabled = true; ctx.drawImage(shadeCv, 0, 0, W, H);
}
function weather(d) { // in the small picture, so drops and flakes are as chunky as the rest
  if (!d) return; const now = performance.now() / 1000, rain = d.sky === "rain" || d.sky === "storm", snow = d.sky === "snow" || d.sky === "blizzard"; if (!rain && !snow) return; if (rain) { ctx.fillStyle = "#1b2a4a22"; ctx.fillRect(0, 0, W, H); }
  ctx.fillStyle = rain ? "#cfe4f2aa" : "#ffffffe0"; const n = W * H / (d.sky === "storm" || d.sky === "blizzard" ? 620 : 1300); for (let i = 0; i < n; i++) { const v = rain ? 300 : 28, X = (hash(i, 1) * W * 1.2 + (rain ? now * 45 : Math.sin(now + i) * 9)) % W | 0, Y = (hash(i, 2) * H + now * v * (.8 + hash(i, 4) * .4)) % H | 0; if (rain) { ctx.fillRect(X, Y, 1, 3); ctx.fillRect(X + 1, Y + 3, 1, 3); } else ctx.fillRect(X, Y, 1 + i % 2, 1 + i % 2); }
}

// ---- panels ------------------------------------------------------------------------------------------
let uiAt = 0, lastKey = "";
function ui(s) {
  $("head").style.left = t / M.end * 100 + "%"; const n = performance.now(); if (n - uiAt < 200) return; uiAt = n;
  $("date").textContent = nightless(t) ? dateOf(t) + (live ? "" : `, hour ${Math.floor(t % DAY) + 1}`) : `${dateOf(t)}, ${clock(t)}`; $("weather").textContent = `${s.day.sky}, ${s.day.temp}°`; $("status").textContent = M.waiting ? M.waiting.paused ? "Paused on the start page" : `Waiting for ${M.waiting.for}` : M.complete ? (M.end / DAY > M.yearDays ? `Year ${Math.floor(t / DAY / M.yearDays) + 1} of ${Math.ceil(M.end / DAY / M.yearDays)}` : `Day ${Math.floor(t / DAY) + 1} of ${+(M.end / DAY).toFixed(1)}`) : M.broken ? `Broke off at day ${+(M.end / DAY).toFixed(1)}: a mistake in the program` : M.stopped ? `Stopped at day ${+(M.end / DAY).toFixed(1)}` : `Still recording: day ${+(M.end / DAY).toFixed(1)}`; panel(false, s);
}
const evHtml = e => `<button class="ev ${e.w > 2 ? "big" : ""} ${e.t > t ? "later" : ""}" data-t="${e.t}" ${e.at ? `data-x="${e.at[0]}" data-y="${e.at[1]}"` : ""} ${e.who?.[0] ? `data-p="${e.who[0]}"` : ""}><small>${dateOf(e.t)}, ${hourOf(e.t)}</small>${esc(e.text)}</button>`;
const listOf = a => a.length < 3 ? a.join(" and ") : a.slice(0, -1).join(", ") + " and " + a.at(-1);
const talkRow = (k, pre = "") => `<button class="ev ${k.t > t ? "later" : ""} ${t >= k.t && t < k.t1 ? "now" : ""}" data-k="${k.t}"><small>${dateOf(k.t)}, ${hourOf(k.t)}${k.kind === "gathering" ? ", gathering" : ""}</small>${pre}${listOf(k.who.map(i => esc(M.byId[i]?.name)))}<span class="quote">${esc(k.lines[0].say)}</span></button>`;
const cap = s => s[0].toUpperCase() + s.slice(1), alive0 = p => isAlive(p, t), jump = (at, xy) => `data-t="${at}"${xy ? ` data-x="${xy[0]}" data-y="${xy[1]}"` : ""}`;
const meter = (l, v, low) => `<div>${l}</div><div class="meter ${low ? "low" : ""}" role="img" aria-label="${l} ${v} out of 100"><i style="width:${v}%"></i></div>`;
// The storyteller is started from here, and the page follows how far it has got.
let teller = null, telling = null;
const canTell = () => !live && M.minds && M.end - (mind.story?.upto || 0) >= (M.complete ? 1 : 4 * DAY);
function tellHtml() {
  if (live) return ""; if (teller?.running) return `<p class="soft" role="status">The storyteller is writing${mind.story?.upto ? `. Told up to day ${Math.round(mind.story.upto / DAY)} of ${Math.floor(M.end / DAY)}` : ""}. This takes a minute or two, and longer while somebody is playing.</p>`;
  const bad = teller?.error ? `<p class="soft" role="status">${esc(teller.error)}</p>` : ""; if (!M.minds) return `<p class="soft">Nobody in this recording has thoughts of their own, so there is no story to tell.</p>`;
  return bad + (canTell() ? `<p><button class="go" data-tell>${mind.story ? "Write up the newer days" : "Write the story"}</button></p>` : mind.story ? "" : `<p class="soft">It needs at least 4 recorded days.</p>`);
}
async function askTeller(start) {
  const r = await fetch(start ? "/api/story" : `/api/story?run=${encodeURIComponent(rec)}`, start ? { method: "POST", body: JSON.stringify({ run: rec }) } : {}).then(r => r.json()).catch(() => ({ error: "The viewer's server isn't answering." })), was = teller?.running; teller = r;
  await readStory().catch(() => { }); clearTimeout(telling); if (r.running) telling = setTimeout(askTeller, 2500); if (start || was !== r.running) panel(true);
}
function storyHtml() {
  const S = mind.story; if (!S) return `<p>The storyteller hasn't written anything for this recording yet.</p>` + tellHtml();
  const open = S.threads.map(h => ({ ...h, steps: h.steps.filter(q => q.t <= t) })).filter(h => h.steps.length), row = h => `<details class="thread"${h.done ? "" : " open"}><summary>${esc(h.title)}</summary><p>${esc(h.steps.at(-1).text)}</p><div class="steps">${h.steps.slice(0, -1).reverse().map(q => `<button class="ev" ${jump(q.t, q.at)}><small>${dateOf(q.t)}</small>${esc(q.text)}</button>`).join("")}</div>${h.people.map(i => M.byId[i] ? `<button class="chip" data-p="${i}">${esc(M.byId[i].name)}</button>` : "").join("")}<button class="chip go" ${jump(h.steps.at(-1).t, h.steps.at(-1).at)}>Watch</button></details>`;
  const live = open.filter(h => !h.done).sort((a, b) => b.steps.at(-1).t - a.steps.at(-1).t), done = open.filter(h => h.done), told = S.recaps.filter(r => r.t0 <= t).reverse();
  return tellHtml() + (live.length ? "<h3>Storylines</h3>" + live.map(row).join("") : "") + "<h3>What has happened</h3>" + (told.map(r => `<div class="recap ${r.kind}"><small>${dateOf(r.t0)} to ${dateOf(r.t1 - 1).replace(/^Day/, "day")}</small><h4>${esc(r.title)}</h4><p>${esc(r.text)}</p>${r.moments.map(m => `<button class="ev" ${jump(m.t, m.at)}>${esc(m.text)}</button>`).join("")}</div>`).join("") || "<p>Nothing told yet.</p>") + (done.length ? "<h3>Settled</h3>" + done.map(row).join("") : "") + `<p class="soft">Written by ${esc(S.by)}</p>`;
}
function knowHtml() {
  const C = Object.values(mind.crafts(t)).reverse(), here = r => [...r.knows].filter(i => alive0(M.byId[i])), folk = M.people.filter(p => alive0(p) && isFolk(p)), T = {}; for (const p of folk) for (const [k, v] of Object.entries(mind.learned(p.id, t).tongues)) if (v >= .6) (T[k] ||= []).push(p);
  const item = r => { const w = here(r); return `<div class="craft ${w.length ? "" : "lost"}"><h4>${esc(cap(r.name))}</h4><p>${esc(cap(r.desc))}</p><p class="soft">${r.brought ? `Brought by the ${r.brought === "elf" ? "elves" : r.brought === "dwarf" ? "dwarves" : r.brought + "s"}` : `Worked out by ${esc(M.byId[r.who]?.name)}`}, ${dateOf(r.t).toLowerCase()}. ${w.length ? `Known by ${w.length > 6 ? w.length + " people" : listOf(w.map(i => esc(M.byId[i].name)))}` : "Lost: nobody alive knows it"}.</p></div>`; };
  return `<h3>What people know how to do</h3>${C.map(item).join("") || "<p>Nothing new has been worked out yet.</p>"}<h3>Languages</h3><table>${Object.entries(T).sort((a, b) => b[1].length - a[1].length).map(([k, l]) => `<tr><td>${esc(M.tongues?.[k] || k)}</td><td>${l.length} speak it well</td></tr>`).join("")}</table>`;
}
// ---- debug: every action the villagers choose --------------------------------------------------------------------
let debug = false, asks = null, openAsk = null, onlyWho = "";
async function askOf(mark) {
  if (live) return live.ask(mark);
  if (!asks || asks.rec !== rec || !asks.m.has(mark) && !M.complete) { // a scene that is still being played keeps adding to it
    const r = await fetch(`/recordings/${rec}/asks.jsonl`); asks = { rec, m: new Map((r.ok ? await r.text() : "").split("\n").filter(Boolean).map(l => JSON.parse(l)).map(q => [q.mark, q])) }; }
  return asks.m.get(mark) || { error: "The request behind this action isn't kept with this recording." };
}
// Why the replies before the last one did nothing, in the words the villager was told.
const refused = q => (q.no || []).map(w => `<div class="mem"><small>Turned down</small>${esc(w)}</div>`).join("");
const goalHtml = g => `<div class="mem"><small>${g.change === "done" ? "Done, " : g.change === "drop" ? "Dropped, " : "Since "}${dateOf(g.change === "done" || g.change === "drop" ? g.t : g.since).toLowerCase()}, ${clock(g.change === "done" || g.change === "drop" ? g.t : g.since)}${g.for ? `, for ${esc(g.for)}` : ""}</small>${esc(cap(g.what))}${g.why ? `<small>${esc(cap(g.why))}</small>` : ""}</div>`;
// The latest decision of one villager: everything they have stored, which part of it Qwen was told, and the exact request and reply.
let rules = "Loading"; const readRules = () => { if (rules === "Loading") { rules = "Loading "; json("/api/rules").then(d => { rules = d.rules; panel(true); }, () => { rules = "Loading"; }); } };
let toldOf = null, toldPin = null; // toldPin: an earlier decision they are looking at, instead of the latest one
const toldAll = id => mind.acts.filter(r => r.who === id && r.t <= t + .02), toldAt = (id, all = toldAll(id)) => { const i = all.findIndex(r => r.ask === toldPin); return i < 0 ? all.length - 1 : i; };
function toldHtml(id) {
  readRules();
  const all = toldAll(id), n = toldAt(id, all), r = all[n]; if (!r) return `<p class="soft">They haven't decided anything yet.</p>`;
  if (toldOf?.mark !== r.ask) { toldOf = { mark: r.ask }; const mark = r.ask; askOf(mark).then(q => { if (toldOf?.mark === mark) { toldOf.q = q; panel(true); } }, () => { }); }
  const q = toldOf.q, was = mind.mindAt(id, r.t - .0005), d = mind.did.get(r.ask), told = q?.prompt || "", feels = told.match(/^How you feel: .*$/m)?.[0] || "", nm = i => M.byId[i]?.name ?? "someone";
  const head = `<p><button data-told="${n ? all[n - 1].ask : ""}" ${n ? "" : "disabled"}>Earlier</button> <button data-told="${n < all.length - 2 ? all[n + 1].ask : "last"}" ${n < all.length - 1 ? "" : "disabled"}>Later</button> <span class="soft">Decision ${n + 1} of ${all.length}, ${clock(r.t)}</span></p><p>Chose <b>${esc(r.do)}</b>${r.args.who ? ` with ${esc(r.args.who)}` : ""}${r.args.what ? `: ${esc(r.args.what.replace(/[.]$/, ""))}` : ""}.</p>${r.thought ? `<p class="think">${esc(r.thought)}</p>` : ""}${d ? `<p class="soft">${esc(d.text)}</p>` : ""}`;
  if (!q) return head + `<p class="soft">Fetching what they were told.</p>`; if (q.error) return head + `<p>${esc(q.error)}</p>`;
  const mark = (yes, small, body) => `<div class="mem stored ${yes ? "" : "kept"}"><small>${yes ? "Told" : "Not told"}${small}</small>${body}</div>`, lines = (told.match(/^You remember:\n((?:- .*\n?)*)/m)?.[1] || "").split("\n").filter(Boolean).map(l => l.match(/^- \(([^)]*)\) (.*)$/)).filter(Boolean), mem = [...was.mem.map(k => [lines.some(l => l[2] === k.text), k]), ...lines.filter(l => !was.mem.some(k => k.text === l[2])).map(l => [true, { text: l[2], when: l[1] }])], bonds = Object.entries(was.bonds).filter(([, b]) => b.feel).map(([i, b]) => [feels.includes(nm(i)), i, b]), some = l => `${l.filter(k => k[0]).length} of ${l.length} told`;
  return head + `<h3>Goals at that moment</h3>` + (was.goals.map(g => mark(told.includes(g.what), g.for ? `, for ${esc(g.for)}` : "", esc(cap(g.what)))).join("") || `<p class="soft">None.</p>`) +
    (was.digest ? `<h3>What the past was boiled down to</h3>` + [...was.digest.story, ...was.digest.learned].map(w => mark(told.includes(w), "", esc(w))).join("") : "") +
    `<h3>Memories stored, ${some(mem)}</h3>` + mem.sort((a, b) => (b[1].t ?? 1e9) - (a[1].t ?? 1e9)).sort((a, b) => b[0] - a[0]).map(([y, k]) => mark(y, `, ${k.when || (k.old ? "from before" : dateOf(k.t).toLowerCase())}${k.w ? `, weight ${k.w}` : ""}`, esc(k.text))).join("") +
    (feels || bonds.length ? `<h3>Feelings</h3>${feels ? `<p class="soft">Told: ${esc(feels.slice(14))}</p>` : ""}` + bonds.filter(b => !b[0]).map(([y, i, b]) => mark(y, "", `${cap(mind.FEEL[b.feel][0].toUpperCase() + mind.FEEL[b.feel].slice(1))} ${esc(nm(i))}${b.why ? `: ${esc(b.why)}` : ""}`)).join("") : "") +
    `<h3>The whole request</h3><p class="soft">About ${Math.round(told.length / 4).toLocaleString("en")} tokens, besides the rules everybody gets. The reply took ${q.sec < 10 ? q.sec.toFixed?.(1) ?? q.sec : Math.round(q.sec)} s and ${q.tok} tokens${q.bad ? `, after ${q.bad} unusable ${q.bad > 1 ? "replies" : "reply"}` : ""}.</p>${refused(q)}<div class="raw"><pre>${esc(told)}</pre></div><h3>Reply</h3><div class="raw"><pre>${esc(JSON.stringify(q.got, null, 1))}</pre></div><details><summary>The rules everybody gets, as they are now</summary><div class="raw"><pre>${esc(rules)}</pre></div></details>`;
}
function actsHtml() {
  const by = i => M.byId[i]?.name ?? "Someone", arg = a => Object.entries(a).filter(([k, v]) => !["aim", "goal", "remember", "feel"].includes(k) && !(k === "loud" && v === "normal")).map(([k, v]) => `${k}: ${esc(JSON.stringify(v))}`).join(", "), side = a => [a.aim && `next step: ${esc(a.aim)}`, a.goal && `goal, ${{ new: "new", update: "changed", done: "done", drop: "dropped" }[a.goal.change]}: ${esc(a.goal.what || a.goal.number || "")}`, a.remember && `will remember: ${esc(a.remember)}`, a.feel && `feels ${a.feel.by > 0 ? "+" : ""}${a.feel.by} about ${esc(a.feel.who)}: ${esc(a.feel.why)}`].filter(Boolean).map(q => `<small>${q}</small>`).join("");
  const all = mind.acts.filter(r => r.t <= t + .02 && (!onlyWho || r.who === onlyWho)), l = all.slice(-60).reverse(), names = [...new Set(mind.acts.map(r => r.who))].sort((a, b) => by(a) < by(b) ? -1 : 1);
  return `<p class="soft">Every action villagers chose, newest first. Click one to see exactly what they were told and the raw reply.${scene ? " Click somebody in the picture to see everything about them." : ""}</p><p><select id="actwho" aria-label="Whose actions"><option value="">Everyone</option>${names.map(i => `<option value="${i}" ${i === onlyWho ? "selected" : ""}>${esc(by(i))}</option>`).join("")}</select></p>` + (l.map(r => { const d = mind.did.get(r.ask), on = openAsk?.mark === r.ask, q = openAsk?.q; return `<div class="act"><button class="ev" data-ask="${r.ask}" aria-expanded="${on}"><small>${Math.floor(r.t / DAY) === Math.floor(t / DAY) ? "" : dateOf(r.t) + ", "}${clock(r.t)}</small><code><b>${esc(by(r.who))}</b> → ${r.do}(${arg(r.args)})</code>${r.thought ? `<i>${esc(r.thought)}</i>` : ""}${side(r.args)}<small class="came">${d && d.t <= t + .02 ? `Result: ${esc(d.text)}` : "Under way"}</small></button>${on ? `<div class="raw">${q ? q.error ? esc(q.error) : `<p>Qwen took ${Math.round(q.sec)} s and wrote ${q.tok} tokens${q.bad ? `, after ${q.bad} unusable ${q.bad > 1 ? "replies" : "reply"}` : ""}.</p>${refused(q)}<b>Reply</b><pre>${esc(JSON.stringify(q.got, null, 1))}</pre><b>What they were told</b><pre>${esc(q.prompt)}</pre>` : "Fetching"}</div>` : ""}</div>`; }).join("") || `<p>No actions yet. In worlds from before villagers chose everything themselves, there are none to show.</p>`);
}
$("debug").onclick = () => { debug = !debug; $("debug").textContent = `Debug: ${debug ? "on" : "off"}`; const b = document.querySelector("[data-tab=acts]"); b.hidden = !debug; (debug ? b : document.querySelector("[data-tab]:not([hidden])")).click(); };
$("panel").addEventListener("change", e => { if (e.target.id === "actwho") { onlyWho = e.target.value; panel(true); } });

function panel(force, s = S) {
  if (!M || !s?.c) return; const passed = events.filter(e => e.t <= t).length; let key = [tab, sel?.p, sel?.b, sel?.k?.t, part, eyes, showThoughts, follow, live?.key(), sel?.k ? t >= sel.k.t && t < sel.k.t1 ? mind.lineAt(sel.k, t) : t < sel.k.t : sel?.p && part !== "now" ? Math.floor(t * 2) / 2 | 0 : tab === "talk" && !sel ? mind.talks.filter(k => k.t <= t).length : tab === "story" || tab === "know" ? Math.floor(t / 6) : tab === "chronicle" && !sel ? passed : tab === "acts" && !sel ? mind.acts.filter(r => r.t <= t).length + "/" + mind.did.size + $("panel").matches(":hover") * 0 : Math.floor(t * 2), M.chunks].join(); if (sel?.p && part === "told") key = `told ${sel.p} ${toldAll(sel.p)[toldAt(sel.p)]?.ask}`; if (!force && key === lastKey) return; lastKey = key; const el = $("panel"); let h = "";
  if (sel?.p) {
    const p = M.byId[sel.p], a = at(p.id, t, s.c), st = s.day.people[p.id], name = id => M.byId[id] ? `<button class="who" data-p="${id}"><span>${esc(M.byId[id].name)}</span>` : "", kids = M.people.filter(q => q.parents.includes(p.id) && (q.born == null || q.born <= t)), know = mind.learned(p.id, t);
    h = `<button data-back>Back</button> <button data-follow>${follow ? "Stop following" : "Follow"}</button><h2>${esc(p.name)}</h2><p class="soft">${isAlive(p, t) ? `${ageOf(p, t)} years old, ${raceOf(p) ? raceOf(p) + ", " : ""}${jobOf(p, t)}` : p.died != null && t >= p.died ? `Died ${dateOf(p.died).toLowerCase()}` : "Not here yet"}</p>`; if (mind.story?.cast[p.id] && alive0(p)) h += `<p>${esc(mind.story.cast[p.id].now)}</p>`;
    const nm = id => esc(M.byId[id]?.name ?? "someone"), mine = events.filter(e => e.t <= t && e.who?.includes(p.id)), has = mind.rows.length > 0, alive = isAlive(p, t), m = has ? mind.mindAt(p.id, t) : null;
    if (has) h += `<div class="parts">${[["now", "Now"], ["mind", "Mind"], ["skill", "Skills"], ["life", "Life"], ...(mind.acts.some(r => r.who === p.id) ? [["told", "What Qwen sees"]] : [])].map(([k, l]) => `<button data-part="${k}" aria-pressed="${part === k}">${l}</button>`).join("")}<button data-eyes aria-pressed="${eyes}" title="Dark places are ones they have never seen">Their eyes</button></div>`;
    const show = has ? part : "all";
    if (show === "now" || show === "all") {
      if (a && alive) { h += `<p>${esc(a.why || "")}</p>`; if (st) h += meter("Health", st[1], st[1] < 40) + meter("Fed", 100 - st[0], st[0] > 40) + (st[2] ? "<p>Ill in bed</p>" : ""); const c = mind.carries(p.id, t); if (c) h += `<p>Carries ${esc(c)}.</p>`; }
      if (m && (m.goals.length || m.past.length)) h += "<h3>Goals</h3>" + (m.goals.map(goalHtml).join("") || `<p class="soft">None right now.</p>`);
      if (m?.thought) h += `<h3>${m.thought.kind === "choice" ? "Last big decision" : "Looking back"}</h3><p class="soft">${dateOf(m.thought.t)}${m.thought.cause ? ". " + esc(m.thought.cause) : ""}</p><p class="think">${esc(m.thought.thought)}</p>${m.thought.do ? `<p>Decided ${esc(mind.deedText(m.thought, id => M.byId[id]?.name))}.</p>` : ""}`;
      if (a && alive) { const d0 = Math.floor(t / DAY) * DAY, day = []; for (const l of a.L) if (l[1] > d0 && l[0] < d0 + DAY && l[2] !== "walk" && l[4] !== day.at(-1)?.[4]) day.push(l); h += `<h3>Today</h3><div class="day">${day.map(l => `<div class="${l[0] <= t && t < l[1] ? "on" : ""}"><time>${clock(Math.max(l[0], d0))}</time><span>${esc(l[4])}</span></div>`).join("")}</div>`; }
    }
    if (show === "mind") {
      h += `<p class="soft">${esc(p.nature || "")}</p>${m.want ? `<p>Wants ${esc(m.want)}.</p>` : ""}${p.secret ? `<h3>Secret</h3><p>${esc(p.secret)}</p>` : ""}`;
      const f = Object.entries(m.bonds).sort((x, y) => Math.abs(y[1].feel) - Math.abs(x[1].feel)); if (f.length) h += "<h3>Feelings that have changed</h3>" + f.map(([i, r]) => `<button class="who" data-p="${i}"><span>${mind.FEEL[r.feel][0].toUpperCase() + mind.FEEL[r.feel].slice(1)} ${nm(i)}</span></button><p class="soft why">${esc(r.why)}</p>`).join("");
      if (m.past.length) h += "<h3>Goals they are finished with</h3>" + m.past.slice(-12).reverse().map(goalHtml).join("");
      { const l = Object.entries(m.known).filter(([i]) => M.byId[i]); if (l.length) h += "<h3>What they know about others</h3>" + l.map(([i, k]) => `<button class="who" data-p="${i}"><span>${nm(i)}</span></button>` + Object.values(k).slice(-6).map(r => `<div class="mem"><small>${r.by.length ? `Heard from ${r.by.map(nm).join(", ")}` : /^(said|kept)/.test(r.key) ? "Knows it firsthand" : `Was there${r.n > 1 ? `, ${r.n} times` : ""}`}, ${dateOf(r.t).toLowerCase()}</small>${esc(cap(r.what))}</div>`).join("")).join(""); }
      if (m.digest) h += `<h3>What has happened to them</h3>${m.digest.story.map(w => `<div class="mem">${esc(w)}</div>`).join("")}<h3>What they have learned</h3>${m.digest.learned.map(w => `<div class="mem">${esc(w)}</div>`).join("") || `<p class="soft">Nothing yet.</p>`}<p class="soft">Boiled down ${dateOf(m.digest.t).toLowerCase()}, from ${m.digest.of} things that happened.</p>`;
      h += `<h3>Remembers</h3>` + [...m.mem].reverse().map(r => `<div class="mem w${r.w}"><small>${r.old ? "From before" : dateOf(r.t)}${r.src ? `, told by ${nm(r.src)}` : ""}</small>${esc(r.text)}</div>`).join("") + (m.lost ? `<p class="soft">${m.lost} smaller memories have faded.</p>` : "");
    }
    if (show === "told") h += toldHtml(p.id);
    if (show === "skill") {
      const sk = Object.entries(know.skills).filter(([, v]) => v >= .1).sort((a, b) => b[1] - a[1]); if (know.master && ageOf(p, t) < 24) h += `<p>Learning ${mind.SKILL[know.master.skill].toLowerCase()} from ${nm(know.master.to)}.</p>`;
      if (sk.length) h += "<h3>Good at</h3>" + sk.map(([k, v]) => meter(mind.SKILL[k], Math.round(v * 100))).join(""); const kn = Object.values(know.knows), C = mind.crafts(t);
      if (kn.length) h += "<h3>Knows how to</h3>" + kn.map(r => `<div class="mem"><small>${esc(C[r.what]?.name || "")}${r.src ? `, shown by ${nm(r.src)}` : ""}</small>${esc(cap(C[r.what]?.desc || r.what))}</div>`).join("");
      if (know.clues.length) h += "<h3>Has noticed</h3>" + know.clues.map(c => `<div class="mem"><small>${dateOf(c.t)}</small>${esc(cap(c.text))}</div>`).join("");
      const to = Object.entries(know.tongues).filter(([, v]) => v > .05).sort((a, b) => b[1] - a[1]); if (to.length) h += "<h3>Languages</h3>" + to.map(([k, v]) => meter(esc(M.tongues?.[k] || k), Math.round(v * 100))).join("");
    }
    if (show === "life" || show === "all") {
      { const l = has ? mind.reputation(p.id, t) : [], some = a => a.length > 3 ? `${a.length} people` : a.map(nm).join(", "); if (l.length) h += "<h3>What people know about them</h3>" + l.slice(0, 12).map(r => `<div class="mem"><small>${[r.saw.length ? `Known firsthand by ${some(r.saw)}` : "", r.heard.length ? `${some([...r.said])} told ${some(r.heard)}` : ""].filter(Boolean).join(". ")}</small>${esc(cap(r.what))}</div>`).join(""); }
      if (m?.story) h += `<h3>Their life, as they tell it</h3><p>${esc(m.story)}</p>`;
      const fam = [[mateOf(p, t), M.byId[mateOf(p, t)]?.died <= t && M.byId[mateOf(p, t)].died != null ? "late partner" : "partner"], ...p.parents.map(i => [i, "parent"]), ...kids.map(k => [k.id, "child"])].filter(([i]) => M.byId[i]); if (fam.length) h += "<h3>Family</h3>" + fam.map(([i, r]) => name(i) + `<span>${r}</span></button>`).join("");
      if (m?.talks.length) h += "<h3>Conversations</h3>" + [...m.talks].reverse().slice(0, 30).map(k => talkRow(k, k.who.includes(p.id) ? "" : "Overheard: ")).join("");
      if (mine.length) h += "<h3>Events</h3>" + mine.map(evHtml).join("");
    }
  } else if (sel?.k) {
    const k = sel.k, on = t >= k.t && t < k.t1 ? mind.lineAt(k, t) : -1, nm = id => esc(M.byId[id]?.name ?? "someone");
    h = `<button data-back>Back</button> <button data-replay>Watch it</button><h2>${listOf(k.who.map(nm))}</h2><p class="soft">${dateOf(k.t)}, ${clock(k.t)}${k.kind === "gathering" ? ". A gathering at the fire" : ""}${k.about ? `. About ${esc(k.about)}` : ""}</p>` +
      k.lines.map((l, i) => `<div class="say ${i === on ? "on" : ""}"><button class="name" data-p="${l.who}">${nm(l.who)}</button>${showThoughts && l.thought ? `<i>${esc(l.thought)}</i>` : ""}<p>${esc(l.say)}</p>${l.raw && !strange(k, l) ? `<p class="soft">${listOf(Object.keys(l.got || {}).map(nm))} caught only part of this, because they are still learning ${esc(M.tongues?.[l.in] || l.in)}.</p>` : l.raw ? `<p class="raw">Spoken in ${esc(M.tongues?.[l.in] || l.in)}: ${esc(l.raw)}</p>${Object.entries(l.got || {}).map(([i, w]) => `<p class="raw">What ${nm(i)} understood: ${esc(w)}</p>`).join("")}` : ""}</div>`).join("") +
      (t >= k.t1 && k.after.length ? "<h3>What they took away</h3>" + k.after.map(q => `<div class="mem"><small>${nm(q.who)}${q.feel ? q.feel > 0 ? ", feeling closer" : ", feeling worse" : ""}</small>${esc(q.remember)}</div>`).join("") : "") + `<p class="soft">${k.heard.length ? `Overheard by ${k.heard.map(nm).join(", ")}.` : "Nobody else heard."}</p>`;
  } else if (sel?.b !== undefined && sel) {
    const b = M.buildings[sel.b], who = M.people.filter(p => isAlive(p, t) && homeOf(p, t) === b.id), its = M.items.filter(i => i.from <= t && i.x > b.x && i.x < b.x + b.w && i.y > b.y && i.y < b.y + b.d), n = {}; its.forEach(i => n[i.k] = (n[i.k] || 0) + 1);
    const count = o => Object.keys(o).filter(k => { const [x, y] = k.split(",").map(Number); return x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.d; }).length;
    h = `<button data-back>Back</button><h2>${(b.called ?? b.kind).replace(/^./, c => c.toUpperCase())}</h2><p class="soft">${b.w} by ${b.d} metres, ${count(s.wall)} wall blocks, ${count(s.floor)} floor blocks, ${count(s.roof)} roof blocks</p>`; if (b.text) h += `<h3>Designed by ${esc(M.byId[b.by]?.name ?? "someone")}</h3><p>${esc(b.text[0].toUpperCase() + b.text.slice(1))}.</p>${b.why ? `<p class="soft">“${esc(b.why)}”</p>` : ""}`;
    if (s.day.pantry[b.id] !== undefined && who.length) h += `<p>${s.day.pantry[b.id]} meals of food on the shelves</p>`; if (who.length) h += "<h3>Lives here</h3>" + who.map(p => `<button class="who" data-p="${p.id}"><span>${esc(p.name)}</span><span>${ageOf(p, t)}, ${raceOf(p) ? raceOf(p) + " " : ""}${jobOf(p, t)}</span></button>`).join(""); if (its.length) h += "<h3>Inside</h3><table>" + Object.entries(n).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("") + "</table>";
  } else if (tab === "me") h = live.html(); else if (tab === "chronicle") h = events.map(evHtml).join("") || "<p>Nothing has happened yet.</p>";
  else if (tab === "story") h = storyHtml();
  else if (tab === "acts") { if (!force && ($("panel").scrollTop > 40 || openAsk) && $("actwho")) return; h = actsHtml(); }
  else if (tab === "know") h = knowHtml();
  else if (tab === "talk") h = mind.talks.map(k => talkRow(k)).join("") || "<p>Nobody has had a real talk yet.</p>";
  else if (tab === "people") { const live = M.people.filter(p => isAlive(p, t) && isFolk(p)), dead = M.people.filter(p => p.died != null && t >= p.died && isFolk(p)); h = `<p class="soft">${live.length} living${dead.length ? `, ${dead.length} dead` : ""}</p>` + live.map(p => `<button class="who" data-p="${p.id}"><span>${esc(p.name)}</span><span>${ageOf(p, t)}, ${raceOf(p) ? raceOf(p) + " " : ""}${jobOf(p, t)}</span></button>`).join("") + dead.map(p => `<button class="who gone" data-p="${p.id}"><span>${esc(p.name)}</span><span>dead</span></button>`).join(""); }
  else { const d = s.day, sum = Object.values(d.food).reduce((a, b) => a + b, 0) + Object.values(d.pantry).reduce((a, b) => a + b, 0), days = Math.floor(sum / d.need); h = `<h2>${days} days of food</h2><p class="soft">Counting the ${M.floor ? "supply pile" : "granary"} and the shelves at home</p><h3>In the ${M.floor ? "supply pile" : "granary"}</h3><table>${Object.entries(d.food).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("")}</table><h3>Elsewhere</h3><table><tr><td>on shelves at home</td><td>${Object.values(d.pantry).reduce((a, b) => a + b, 0)}</td></tr><tr><td>eaten each day</td><td>${d.need}</td></tr><tr><td>timber</td><td>${d.wood}</td></tr></table>`; }
  const keep = el.scrollTop; el.innerHTML = h; el.scrollTop = keep;
  if (sel?.k) el.querySelector(".say.on")?.scrollIntoView({ block: "nearest" });
  if ((tab === "chronicle" || tab === "talk") && !sel) { const now = [...el.querySelectorAll(".ev:not(.later)")].at(-1); if (now) { now.classList.add("now"); if (playing || force) now.scrollIntoView({ block: "center" }); } }
}
$("panel").onclick = e => { const back = e.target.closest("[data-told]"); if (back) { toldPin = back.dataset.told; return panel(true); } if (e.target.closest("[data-tell]")) { e.target.disabled = true; return void askTeller(true); } const ab = e.target.closest("[data-ask]"); if (ab) { const mark = ab.dataset.ask; if (openAsk?.mark === mark) openAsk = null; else { openAsk = { mark }; askOf(mark).then(q => { if (openAsk?.mark === mark) { openAsk.q = q; panel(true); } }); } return panel(true); } const b = e.target.closest("button"); if (!b || live?.click(b)) return; if ("back" in b.dataset) { sel = null; follow = false; } else if ("follow" in b.dataset) follow = !follow; else if (b.dataset.part) { part = b.dataset.part; $("panel").scrollTop = 0; } else if ("eyes" in b.dataset) { eyes = !eyes; if (eyes && cam.z > 22) cam.z = 22; } else if (b.dataset.k) { sel = { k: mind.talks.find(k => k.t === +b.dataset.k) }; follow = false; watch(sel.k); $("panel").scrollTop = 0; } else if ("replay" in b.dataset) watch(sel.k); else if (b.dataset.t) { goto({ t: +b.dataset.t, at: b.dataset.x ? [+b.dataset.x, +b.dataset.y] : null }); } else if (b.dataset.p) { sel = { p: b.dataset.p }; follow = true; $("panel").scrollTop = 0; } panel(true); };
document.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => { tab = b.dataset.tab; sel = null; follow = false; document.querySelectorAll("[data-tab]").forEach(q => q.setAttribute("aria-selected", q === b)); $("panel").scrollTop = 0; panel(true); });
const watch = k => { t = Math.max(0, k.t - .015); cam.x = k.at[0]; cam.y = k.at[1] - 1.5; cam.z = Math.max(cam.z, 40); if (speed > 10) setSpeed(1); setPlay(true); panel(true); };
function goto(e) { t = Math.max(0, e.t - .6); follow = false; if (e.at) { cam.x = e.at[0]; cam.y = e.at[1] - 1; cam.z = Math.max(cam.z, 26); } if (speed > 3) setSpeed(1); setPlay(true); panel(true); }

// ---- controls ------------------------------------------------------------------------------------------
function drawTicks() { const c = $("ticks"), r = devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight, g = c.getContext("2d"); c.width = w * r; c.height = h * r; g.scale(r, r); const n = M.end / DAY; for (let d = 0; d < n; d += 24) { g.fillStyle = ["#4f6b39", "#7b8338", "#8d5f2f", "#73828c"][d / 24 % 4]; g.fillRect(d / n * w, 0, 24 / n * w + 1, h); } for (const k of mind.talks) { g.fillStyle = "#a9d3ee"; g.fillRect(k.t / M.end * w, h * .82, 1.5, h * .18); } for (const e of events) if (e.w > 1) { g.fillStyle = e.w > 2 ? "#fff1c4" : "#fff1c466"; g.fillRect(e.t / M.end * w, e.w > 2 ? 0 : h * .55, e.w > 2 ? 2 : 1, h); } if (!scene) for (const k of fights()) { g.fillStyle = "#e2574c"; g.fillRect(k.t / M.end * w, 0, Math.max(2, (k.end - k.t) / M.end * w), h * .28); } }
const setPlay = v => { playing = v; $("play").textContent = v ? "Pause" : "Play"; }, setSpeed = v => { speed = v; $("speed").value = v; };
$("speed").innerHTML = SPEEDS.map(([v, l]) => `<option value="${v}">${l}</option>`).join(""); $("speed").onchange = e => speed = +e.target.value;
$("play").onclick = () => { if (!playing && t >= M.end - .02) t = 0; setPlay(!playing); };
const key = events => events.filter(e => e.w > 2 && e.at); $("next").onclick = () => { const e = key(events).find(e => e.t > t + .7); if (e) goto(e); }; $("prev").onclick = () => { const e = key(events).filter(e => e.t < t - 1.5).at(-1); goto(e || { t: 0 }); };
let scrub = false; const seek = e => { const r = $("line").getBoundingClientRect(); t = Math.max(0, Math.min(.9999, (e.clientX - r.left) / r.width)) * M.end; panel(true); }; $("line").onpointerdown = e => { scrub = true; $("line").setPointerCapture(e.pointerId); seek(e); }; $("line").onpointermove = e => scrub && seek(e); $("line").onpointerup = () => scrub = false;
let raw = cam.z; // the zoom asked for. What is shown goes in whole steps
const zoomAt = (k, X = W / 2, Y = H / 2) => { const a = wx(X), b = wy(Y); if (snap(raw) !== cam.z) raw = cam.z; raw = Math.max(Math.min(W / map.w, H / map.h) * .95, Math.min(112, raw * k)); cam.z = snap(raw); cam.x += a - wx(X); cam.y += b - wy(Y); };
cv.addEventListener("wheel", e => { e.preventDefault(); zoomAt(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0016)), e.offsetX, e.offsetY); }, { passive: false });
let drag = null; const personAt = (X, Y) => [...hits].reverse().find(([, a, top, d]) => Math.abs(X - sx(a.x)) < Math.max(9, d.w / 2 * cam.z) && Y > sy(top) - 4 && Y < Math.max(sy(a.y) + 5, sy(top) + 18));
cv.onpointerdown = e => { drag = { x: e.offsetX, y: e.offsetY, cx: cam.x, cy: cam.y, moved: false }; cv.setPointerCapture(e.pointerId); };
cv.onpointerleave = () => point = null;
cv.onpointermove = e => { point = drag ? null : [e.offsetX, e.offsetY]; if (!drag) { hover = personAt(e.offsetX, e.offsetY)?.[0].id ?? null; cv.style.cursor = hover ? "pointer" : ""; return; } const dx = e.offsetX - drag.x, dy = e.offsetY - drag.y; if (Math.hypot(dx, dy) > 4) { drag.moved = true; follow = false; cv.classList.add("drag"); } if (drag.moved) { cam.x = Math.max(0, Math.min(map.w, drag.cx - dx / cam.z)); cam.y = Math.max(0, Math.min(map.h, drag.cy - dy / cam.z)); } };
cv.onpointerup = e => { cv.classList.remove("drag"); if (live && drag && !drag.moved) { live.tap(personAt(e.offsetX, e.offsetY)?.[0].id, wx(e.offsetX), wy(e.offsetY)); drag = null; return; } if (drag && !drag.moved) { const h = personAt(e.offsetX, e.offsetY), X = wx(e.offsetX), Y = wy(e.offsetY), b = M.buildings.find(b => !(b.from > t) && X > b.x && X < b.x + b.w && Y > b.y - 1 && Y < b.y + b.d); sel = h ? { p: h[0].id } : b ? { b: b.id } : null; follow = !!h && !scene; if (scene && h && !["told", "mind"].includes(part)) part = "told"; panel(true); } drag = null; };
$("zoomin").onclick = () => zoomAt(1.4); $("zoomout").onclick = () => zoomAt(1 / 1.4); $("home").onclick = () => { follow = false; toFolk(); cam.z = 16; };
$("thoughts").onclick = () => { showThoughts = !showThoughts; $("thoughts").textContent = `Thoughts: ${showThoughts ? "shown" : "hidden"}`; panel(true); };
// Where most people are at this moment. On a floor that is seldom the middle of the map.
function toFolk() { const c = chunkAt(t)?.[1], l = c ? M.people.filter(p => isFolk(p) && isAlive(p, t)).map(p => at(p.id, t, c)).filter(Boolean) : [], mid = k => l.map(a => a[k]).sort((a, b) => a - b)[l.length >> 1]; cam.x = l.length ? mid("x") : map.village[0]; cam.y = l.length ? mid("y") : map.village[1]; return l.length; }
let fought = { n: -1, l: [] };
const fights = () => fought.n === events.length ? fought.l : (fought = { n: events.length, l: fightsIn(events) }).l;
const fighting = () => fights().some(k => t > k.t - .1 && t < k.end + .1); // a fight always runs at the speed that was picked
const fightsIn = events => events.filter(e => e.at && / (hits|wounds|kills|shoots) /.test(e.text)).reduce((l, e) => { const q = l.at(-1); if (q && e.t - q.end < .6) q.end = e.t; else l.push({ t: e.t, end: e.t, at: e.at }); return l; }, []);
$("nextfight").onclick = () => { const k = fights().find(k => k.t > t + .1); if (k) { sel = null; follow = false; watch({ t: k.t - .08, at: k.at }); } else $("nextfight").textContent = "No more fights"; setTimeout(() => $("nextfight").textContent = "Next fight", 2500); };
const paintSlow = () => { $("slowtalk").textContent = `Slow for talk: ${linger ? "on" : "off"}`; $("slowtalk").setAttribute("aria-pressed", linger); };
$("slowtalk").onclick = () => { linger = !linger; localStorage.setItem("slowtalk", linger ? "on" : "off"); paintSlow(); };
$("nexttalk").onclick = () => { const k = mind.talks.find(k => k.t > t + .001); if (k) { sel = { k }; follow = false; watch(k); } };
$("rec").onchange = e => { location.search = "?run=" + encodeURIComponent(e.target.value); };
$("roofs").onclick = () => { roofMode = { auto: "on", on: "off", off: "auto" }[roofMode]; $("roofs").textContent = "Roofs: " + roofMode; };
addEventListener("keydown", e => { if (/INPUT|SELECT|TEXTAREA|BUTTON/.test(e.target.tagName) || !$("art").hidden || live && !"+-=".includes(e.key)) return; const m = 60 / cam.z; if (e.key === " ") { e.preventDefault(); $("play").click(); } else if (!live && ",.".includes(e.key)) { t = Math.max(0, Math.min(M.end - .01, t + (e.key === "," ? -.25 : .25))); panel(true); } else if (e.key === "ArrowLeft") cam.x -= m; else if (e.key === "ArrowRight") cam.x += m; else if (e.key === "ArrowUp") cam.y -= m; else if (e.key === "ArrowDown") cam.y += m; else if (e.key === "+" || e.key === "=") zoomAt(1.2); else if (e.key === "-") zoomAt(1 / 1.2); });
addEventListener("resize", resize);

// ---- every drawing, side by side -----------------------------------------------------------------------------
let sheet = 1;
function artView() {
  $("sheets").innerHTML = Object.entries(SHEETS).map(([n, [l]]) => `<button data-n="${n}" class="${+n === sheet ? "sel" : ""}"><span>${l}</span></button>`).join("");
  const [label, all] = SHEETS[sheet], r = devicePixelRatio || 1, drawn = n => TEXTURES.has(sheet) || sheet < 9 || thing(n), list = all.filter(drawn), rest = all.filter(n => !drawn(n)); $("sheetname").textContent = label; $("sheetnotes").textContent = rest.length ? `Not drawn yet: ${rest.join(", ")}.${sheet === 9 || sheet === 10 ? " Houses in the world are put together from walls, windows and roofs." : ""}` : ""; $("cells").innerHTML = list.map(n => `<figure><canvas width="${260 * r}" height="${200 * r}"></canvas><figcaption>${esc(n)}</figcaption></figure>`).join("");
  $("cells").querySelectorAll("canvas").forEach((c, i) => {
    const g = c.getContext("2d"), n = list[i]; g.imageSmoothingEnabled = false;
    if (TEXTURES.has(sheet)) { const look = ["spring grass", "summer grass", "autumn grass", "-", "snow"].indexOf(n), kind = { "bare earth": 7, "ploughed field": 9, mud: 7, sand: 2, "forest floor": 4, marsh: 5, gravel: 6, rock: 6, "shallow water": 1, "deep water": 0, ice: 1, "dirt road": 8 }[n] ?? 3, row = String.fromCharCode(65 + kind).repeat(8); if (sheet === 15) g.drawImage(groundPic(Array(8).fill(row), 8, 8, 0, 0, Math.max(0, look), 8), 0, 0, 65, 50, 0, 0, c.width, c.height); else for (let y = 0; y < 3; y++) for (let x = 0; x < 4; x++) { const b = block({ "log wall": "timber", "plaster and beams": "wattle" }[n] || n, all.indexOf(n) < 8 ? "floor" : "face", x + y * 3); g.drawImage(b, x * 64 * r, y * b.height * 4 * r, 64 * r, b.height * 4 * r); } return; }
    const s = pic(n), k = Math.max(1, Math.floor(Math.min(c.width * .9 / s.c.width, c.height * .9 / s.c.height, 5 * r))); g.drawImage(s.c, (c.width - s.c.width * k) >> 1, c.height * .95 - s.c.height * k | 0, s.c.width * k, s.c.height * k);
  });
}
$("artopen").onclick = () => { $("art").hidden = false; setPlay(false); artView(); }; $("artclose").onclick = () => { $("art").hidden = true; }; $("sheets").onclick = e => { const b = e.target.closest("button"); if (b) { sheet = +b.dataset.n; artView(); } };

// ---- waiting for the recording ------------------------------------------------------------------------
// Playback has caught up with a recording that is still being made: say whom its clock is waiting for, and why that takes so long.
const waits = { on: false, since: 0, busy: false };
const STAGE = { line: "waiting for a free slot", thinking: "Qwen is deciding", paused: "paused on the start page", offline: "the desktop can't be reached. It keeps trying" };
async function waiting() {
  const end = scene ? M?.upto : M?.end, gap = end - t, going = M && !live && M.upto != null && !M.complete && !M.stopped;
  if (!going || !(gap < (waits.on ? .15 : .03))) { waits.on = false; waits.since = 0; $("waits").hidden = true; return; }
  waits.since ||= performance.now(); if (performance.now() - waits.since < 600 || waits.busy) return;
  waits.busy = true;
  try {
    const r = await fetch(`/recordings/${rec}/waits.json`), d = r.ok ? await r.json() : null, now = Date.parse(r.headers.get("Date")) / 1000 || Date.now() / 1000;
    const line = await json("/api/jobs").catch(() => null);
    waits.on = true; paintWaits(d, now, line);
  } catch { /* the page's own server is gone, and the rest of the page says so */ } finally { waits.busy = false; }
}
function paintWaits(d, now, board) {
  const long = s => s < 90 ? `${Math.max(0, Math.round(s))} s` : `${Math.round(s / 60)} min`, el = $("waits"), at = d ? d.hour : M.upto, when = `The recording has got to ${dateOf(at)}, ${hourOf(at)}, and you have seen all of it.`;
  const row = q => `<li class="${q.at === "offline" ? "bad" : ""}"><span>${esc(q.who || "The village")}<small>${STAGE[q.at]}${q.at === "thinking" && q.what ? ` ${esc(q.what)}` : ""}${q.go > 1 ? `. Asked again, because ${q.go > 2 ? "two answers" : "one answer"} couldn't be used` : ""}</small></span><time>${long(now - q.asked)}</time></li>`;
  const stale = d && now - d.at > 8, holds = d?.open.filter(q => q.holds) || [], rest = d?.open.filter(q => !q.holds) || [], names = holds.map(q => q.who).filter(Boolean);
  const title = !d ? "Waiting for the recording" : stale ? "The recorder has gone quiet" : holds.some(q => q.at === "paused") ? "The recording is paused" : names.length === 1 ? `Waiting for ${names[0]}` : names.length ? `Waiting for ${names.length} people` : "Working out what happens next";
  const others = board?.jobs.filter(j => j.key !== (d?.key || rec) && j.quick > 0) || [], mine = !d && board?.jobs.find(j => j.key === rec), s = board?.slots?.quick, stuck = s?.[2], slots = stuck ? `<p><strong>Qwen seems to be stuck.</strong> It hasn't written a word for ${long(stuck)}, although ${s[1]} of its slots are busy. The model on the desktop may need a restart. Nothing is lost, and the recording carries on by itself.</p>` : s && s[0] && (!d || d.open.some(q => q.at === "line")) ? `<p>${s[1]} of ${s[0]} slots on the desktop are busy${others.length ? `. Also using them: ${others.map(j => j.key === "tests" ? `the test cases (${j.quick})` : j.key === "world" ? `the world you walk in (${j.quick})` : `${esc(j.key)} (${j.quick})`).join(", ")}` : ""}.</p>` : "";
  const few = at => { const l = rest.filter(q => q.at === at).map(q => q.who || "the village"); return l.length ? l.slice(0, 5).map(esc).join(", ") + (l.length > 5 ? ` and ${l.length - 5} more` : "") : ""; }, also = [["thinking", "Also deciding, without holding it up yet"], ["line", "Next, once a slot is free"]].map(([k, w]) => few(k) && `<p>${w}: ${few(k)}.</p>`).join("");
  const older = d ? "" : `<p>${mine?.paused ? "It is paused on the start page." : M.waiting ? `${esc(M.waiting.for)} can't be reached. It carries on by itself.` : mine?.quick || mine?.waiting ? `Qwen is working on ${mine.quick} of its decisions, and ${mine.waiting} are waiting for a free slot.` : "It is working out what happens next."}</p><p>It was started before recordings could say whom they are waiting for. It will from the next time it is started.</p>`;
  el.innerHTML = `<h2>${esc(title)}</h2><p>${when}</p>${stale ? `<p>It last reported ${long(now - d.at)} ago.</p>` : `${older}${holds.length ? `<ul>${holds.slice(0, 6).map(row).join("")}</ul>` : ""}${slots}${also}`}`;
  el.style.bottom = `${$("bar").offsetHeight + 12}px`; el.hidden = false;
}

// ---- start -------------------------------------------------------------------------------------------------
(async () => {
  if (live) { document.body.classList.add("live"); resize(); setSpeed(1); const h = await live.start({ $, esc, json, at, isAlive, isFolk, ageOf, jobOf, clock, dateOf, mind, view: s => { const a = live.where(); return mind.view(a.x, a.y, mind.rangeAt(nightless(t) ? 12 : t, s.day.sky, season(t) === 3), map, s.wall, S.v); }, screen: (x, y) => [sx(x), sy(y)], size: () => [W, H], state: () => S, now: () => t, set: m => { m.byId = Object.fromEntries(m.people.map(p => [p.id, p])); M = m; }, events: l => { events = l; }, eyes: v => { if (v !== undefined) eyes = v; return eyes; }, all: v => { showThoughts = v; }, panel, select: id => { tab = "people"; sel = { p: id }; panel(true); }, cam, tall: () => map?.h ?? 0, follow: id => { sel = { p: id }; follow = true; panel(true); }, free: all => { follow = false; if (all) sel = null; if (all) panel(true); } }); map = h.map; t = h.now; cam.x = map.village[0]; cam.y = map.village[1]; cam.z = 40; resize(); requestAnimationFrame(frame); return; }
  if (scene) document.body.classList.add("scene"); resize(); setSpeed(1); const runs = await json("/api/recordings"); const asked = rec; if (!runs.includes(rec) && !scene) { rec = runs[0]; if (params.get("run") && rec) { const n = $("status"), say = document.createElement("div"); say.textContent = `"${asked}" hasn't saved its first days yet. Showing "${rec}" for now; reload in a few minutes.`; say.className = "muted"; n.before(say); setTimeout(() => say.remove(), 20000); } } $("rec").innerHTML = runs.filter(r => r === rec || !r.startsWith("test-case-")).map(r => `<option ${r === rec ? "selected" : ""}>${esc(r)}</option>`).join(""); if (!rec) { $("date").textContent = "No recording yet. Run: python3 sim/run.py"; return; }
  map = await json(`/recordings/${rec}/map.json`); await refresh(); t = +(params.get("t") ?? 7.2); resize(); if (params.has("sees")) { const n = {}; for (const r of mind.acts) if (r.t <= t) n[r.who] = (n[r.who] || 0) + (r.thought ? 100 : 1); const who = Object.keys(n).sort((x, y) => n[y] - n[x])[0]; if (who) { sel = { p: who }; part = "told"; follow = true; playing = false; } } fitScene(); requestAnimationFrame(frame);
  if (!live && !scene) for (let n = 0; n < 40 && !chunks.get(Math.floor(t / M.chunkHours)); n++) { chunkAt(t); await new Promise(r => setTimeout(r, 100)); } if (!live && !scene && M.floor) toFolk();
  if (!live && !scene) { linger = localStorage.getItem("slowtalk") === "on"; paintSlow(); }
  askTeller(); setInterval(() => readStory().catch(() => { }), 8000);
  setInterval(() => { if (!M.complete) refresh().catch(() => { }); }, scene ? 800 : 3000); setInterval(waiting, 500);
  Object.assign(window, { dbg: { cam, set: v => t = v, get t() { return t; }, get M() { return M; }, setPlay, setSpeed, linger: v => linger = v, select: id => { sel = { p: id }; follow = true; panel(true); },
    inner: on => { if (on === inner) return; inner = on; if (on && !sel) tab = "acts"; if (sel?.p) part = "told"; document.body.classList.toggle("inner", on); resize(); fitScene(); panel(true); }, stats: () => { const s = world(t), a = performance.now(); for (let i = 0; i < 20; i++) render(s, .016); return +((performance.now() - a) / 20).toFixed(1); } } });
})().catch(e => { $("date").textContent = "Could not load the recording"; console.error(e); });
