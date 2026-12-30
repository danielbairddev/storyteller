// Style B: chunky pixels, big heads, dark outlines, few colours and calm ground. Everything is drawn here, 16 pixels to a tile.
export const INK = "#2a1a26";
const mixed = new Map();
// Darker leans to violet and lighter to warm yellow, so the shades never look grey.
export function mix(h, k) {
  const key = h + k; let c = mixed.get(key); if (c) return c; const n = parseInt(h.slice(1), 16), t = k < 0 ? [38, 22, 54] : [255, 240, 190], a = Math.abs(k);
  c = "#" + [n >> 16, n >> 8 & 255, n & 255].map((v, i) => Math.round(v + (t[i] - v) * a).toString(16).padStart(2, "0")).join(""); mixed.set(key, c); return c;
}
const rgbOf = new Map(), rgb = h => { let c = rgbOf.get(h); if (!c) { const n = parseInt(h.slice(1), 16); rgbOf.set(h, c = [n >> 16, n >> 8 & 255, n & 255]); } return c; };
export const hash = (x, y) => { let n = Math.imul(x, 374761393) + Math.imul(y, 668265263) | 0; n = Math.imul(n ^ n >>> 13, 1274126177); return ((n ^ n >>> 16) >>> 0) / 4294967296; };

export class Pix { // a small picture. x and y may be fractions, they are rounded
  constructor(w, h, seed = 1) { this.w = w; this.h = h; this.p = new Array(w * h).fill(null); this.s = seed * 7919 + 13; }
  rnd() { this.s = (this.s * 16807 + 11) % 2147483647; return this.s / 2147483647; }
  at(x, y) { return x < 0 || y < 0 || x >= this.w || y >= this.h ? null : this.p[y * this.w + x]; }
  set(x, y, c) { x = Math.round(x); y = Math.round(y); if (x >= 0 && y >= 0 && x < this.w && y < this.h) this.p[y * this.w + x] = c; return this; }
  rect(x, y, w, h, c) { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) this.set(x + i, y + j, c); return this; }
  box(x, y, w, h, c) { this.rect(x, y, w, h, c); for (let i = 0; i < w; i++) { this.set(x + i, y, mix(c, .28)); this.set(x + i, y + h - 1, mix(c, -.3)); } for (let j = 1; j < h; j++) this.set(x + w - 1, y + j, mix(c, -.3)); return this; } // lit from the top left
  oval(cx, cy, rx, ry, c) { for (let y = Math.floor(cy - ry); y <= cy + ry; y++) for (let x = Math.floor(cx - rx); x <= cx + rx; x++) { const a = (x - cx) / rx, b = (y - cy) / ry; if (a * a + b * b > 1) continue; const l = a * .7 + b; this.set(x, y, l < -.85 ? mix(c, .42) : l < -.3 ? mix(c, .2) : l > .75 ? mix(c, -.36) : l > .35 ? mix(c, -.17) : c); } return this; }
  line(x0, y0, x1, y1, w, c) { const n = Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))) || 1; for (let i = 0; i <= n; i++) { const x = x0 + (x1 - x0) * i / n, y = y0 + (y1 - y0) * i / n; for (let k = 0; k < w; k++) this.set(x + k, y, w > 1 && k === 0 ? mix(c, .22) : w > 1 && k === w - 1 ? mix(c, -.28) : c); } return this; }
  layer(rows, pal, ox = 0, oy = 0, plain = "") { // each layer gets its own light and shade
    const g = (x, y) => { const c = rows[y]?.[x]; return c && c !== "." ? c : null; };
    rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) { const c = r[x]; if (c === "." || !pal[c]) continue; let col = pal[c]; if (!plain.includes(c)) { if (g(x + 1, y) === null || g(x, y + 1) === null) col = mix(col, -.28); else if (g(x, y - 1) === null) col = mix(col, .22); } this.set(x + ox, y + oy, col); } }); return this;
  }
  bake(outline = true) {
    const { w, h } = this, W = w + 2, H = h + 2, c = new OffscreenCanvas(W, H), g = c.getContext("2d"), im = g.createImageData(W, H), d = im.data, ink = rgb(INK);
    for (let y = -1; y <= h; y++) for (let x = -1; x <= w; x++) { const v = this.at(x, y), i = ((y + 1) * W + x + 1) * 4; let q = v && rgb(v); if (!v && outline && (this.at(x - 1, y) || this.at(x + 1, y) || this.at(x, y - 1) || this.at(x, y + 1))) q = ink; if (q) { d[i] = q[0]; d[i + 1] = q[1]; d[i + 2] = q[2]; d[i + 3] = 255; } }
    g.putImageData(im, 0, 0); return c;
  }
}

// ---- people ------------------------------------------------------------------------------------------------
// Every part is 14 wide. Side views face right.
const HEAD = {
  front: ["....ssssss....", "...ssssssss...", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "..ssWessWess..", "..ssWessWess..", "..cssssssssc..", "...ssssssss...", "....ssssss...."],
  side: ["....ssssss....", "...ssssssss...", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "..ssssssWess..", "..ssssssWesss.", "..sssssssscs..", "...ssssssss...", "....ssssss...."],
  back: ["....ssssss....", "...ssssssss...", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "..ssssssssss..", "...ssssssss...", "....ssssss...."],
};
const CROWN = ["...rrrrrrrr...", "..rrrrrrrrrr..", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr."], NAPE = [...CROWN, ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", "..rrrrrrrrrr..", "...rrrrrrrr..."], as = (rows, c) => rows.map(r => r.replace(/r/g, c));
const PROFILE = [...CROWN, ".rrrrrrrr.rrr.", ".rrrrrr....r..", ".rrrrr........", ".rrrr.........", ".rrrr........."];
const HAIR = {
  short: { front: [...CROWN, ".rr.rrr..rrrr.", ".r...r.....rr.", ".r..........r."], side: [...PROFILE, "..rr.........."], back: NAPE },
  long: { front: [...CROWN, ".rrrr....rrrr.", ".rr........rr.", ".rr........rr.", ".rr........rr.", ".rr........rr.", ".rrr......rrr.", ".rrr......rrr.", "..rr......rr.."], side: [...PROFILE, ".rrrrr........", ".rrrrr........", "..rrrr........", "..rrr........."], back: [...NAPE.slice(0, 8), ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", "..rrrrrrrrrr..", "...rrrrrrrr..."] },
  braids: { front: [...CROWN, ".rrrr.rr.rrrr.", ".rr........rr.", ".r..........r.", "", "", ".r..........r.", ".rr........rr.", ".yy........yy.", ".rr........rr."], side: [...PROFILE, "..rrr.........", "...rr.........", "...yy.........", "...rr.........", "...r.........."], back: [...NAPE, "..rr......rr..", "..yy......yy..", "..rr......rr.."] },
  bun: { front: [".....rrrr.....", ...CROWN.slice(1), ".rrrr....rrrr.", ".rr........rr.", ".r..........r."], side: ["..rrr.........", ".rrrrrrrrrr...", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", ...PROFILE.slice(4, 8)], back: [".....rrrr.....", "....rrrrrr....", ...NAPE.slice(2)] },
  bald: { front: ["", "", "", "", "", ".r..........r.", ".rr........rr.", ".rr........rr."], side: ["", "", "", "", "", ".rrr..........", ".rrrr.........", ".rrrr.........", "..rrr........."], back: ["", "", "", "", "", ".rr........rr.", ".rrrrrrrrrrrr.", ".rrrrrrrrrrrr.", "..rrrrrrrrrr..", "...rrrrrrrr..."] },
};
const COVER = { // worn over the hair
  scarf: { front: ["....qqqqqq....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqqqqqqqqqq.", ".qqrrrrrrrrqq.", ".q..........q.", ".q..........q.", ".q..........q."], side: ["...qqqqqq.....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqqqqqqqqrr.", ".qqqqqqqqrrrr.", ".qqqqqqq......", ".qqqqqq.......", ".qqqqq........", "qqqqq.........", "qq............"], back: [...as(NAPE.slice(0, 8), "q"), "...qqqqqqqq...", "....qqqqqq....", ".....rrrr.....", "......rr......", "......rr......"] },
  hood: { front: ["....qqqqqq....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqqqqqqqqqq.", ".qqq......qqq.", ".qq........qq.", ".qq........qq.", ".qq........qq.", ".qqq......qqq.", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqq.yy.qqqq."], side: ["...qqqqqqq....", ".qqqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqqqqqqqqqq.", ".qqqqqqqq...q.", ".qqqqqqq......", ".qqqqqqq......", ".qqqqqqq......", ".qqqqqqqq..q..", "..qqqqqqqqqq..", "..qqqqqqqqqq..", ".qqqqqqqqqy..."], back: [...as(NAPE.slice(0, 9), "q"), "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".qqqqqqqqqqqq.", "..qqqqqqqqqq.."] },
  hat: { front: [".....wwww.....", "....wwwwww....", "...wwwwwwww...", "...nnnnnnnn...", "wwwwwwwwwwwwww", ".wwwwwwwwwwww."], side: [".....wwww.....", "....wwwwww....", "...wwwwwwww...", "...nnnnnnnn...", "wwwwwwwwwwwwww", ".wwwwwwwwwwww."], back: [".....wwww.....", "....wwwwww....", "...wwwwwwww...", "...nnnnnnnn...", "wwwwwwwwwwwwww", ".wwwwwwwwwwww."] },
  helm: { front: ["....mmmmmm....", "..mmmmmmmmmm..", ".mmmmmmmmmmmm.", ".mmmmmmmmmmmm.", ".mmmmmyymmmmm.", ".mm........mm.", ".m..........m."], side: ["....mmmmmm....", "..mmmmmmmmmm..", ".mmmmmmmmmmmm.", ".mmmmmmmmmmmm.", ".mmmmmmmmyymm.", ".mmmmm........", ".mmmm........."], back: as(NAPE.slice(0, 8), "m") },
  cap: { front: ["....qqqqqq....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".nnnnnnnnnnnn."], side: ["....qqqqqq....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".nnnnnnnnnnnnn"], back: ["....qqqqqq....", "..qqqqqqqqqq..", ".qqqqqqqqqqqq.", ".nnnnnnnnnnnn."] },
};
const BEARD = { front: ["..r........r..", "..rr.rrrr.rr..", "...rrrrrrrr...", "...rrrrrrrr...", "....rrrrrr....", ".....rrrr....."], side: ["....rr........", "....rrr..rrr..", ".....rrrrrrr..", "......rrrrrr..", "......rrrrr...", ".......rrr...."] };
const EARS = { front: ["s............s", "ss..........ss", ".s..........s."], side: ["...s..........", "..sss.........", "...ss........."], back: ["s............s", "ss..........ss", ".s..........s."] };
const SHAPE = { // rows from the shoulders down, before the legs
  front: { arm: "..atttttttta..", top: "...tttttttt...", belt: "..hbbbybbbbh..", hem: "...tttttttt...", legs: ["...ppp..ppp...", "...ppp..kkk...", "...ppp..ppp...", "...kkk..ppp..."], feet: ["...kkk..kkk...", "...kkk........", "...kkk..kkk...", "........kkk..."] },
  back: { arm: "..atttttttta..", top: "...tttttttt...", belt: "..hbbbbbbbbh..", hem: "...tttttttt...", legs: ["...ppp..ppp...", "...ppp..kkk...", "...ppp..ppp...", "...kkk..ppp..."], feet: ["...kkk..kkk...", "...kkk........", "...kkk..kkk...", "........kkk..."] },
  side: { arm: "....tttttt....", top: "....tttttt....", belt: "....bbbbby....", hem: "....tttttt....", legs: ["....ppppp.....", "...ppp.ppp....", ".....pppp.....", "...ppp.ppp...."], feet: ["....kkkkkk....", "..kkk...kkk...", ".....kkkk.....", "..kkk...kkk..."] },
};
const TOOLS = { // held upright. Swung forward they turn a quarter
  axe: ["mmm..", "mmmo.", "mmmo.", "...o.", "...o.", "...o.", "...o.", "...o."], hammer: ["mmmmm", "mmmmm", "mmmmm", "..o..", "..o..", "..o..", "..o..", "..o.."], hoe: ["mmmm.", "m..o.", "...o.", "...o.", "...o.", "...o.", "...o.", "...o.", "...o."], sickle: [".mmm.", "m...m", "....m", "...m.", "..o..", "..o.."], spoon: ["oo", "oo", ".o", ".o", ".o", ".o"],
  sword: [".i.", ".im", ".im", ".im", ".im", ".im", ".im", "yyy", ".o."],
  club: [".oo", "ooo", "ooo", "oo.", ".n.", ".n.", ".n."], spear: ["..i", ".im", ".mm", ...Array(9).fill(".o.")],
};
const turn = r => Array.from({ length: Math.max(...r.map(q => q.length)) }, (_, y) => Array.from({ length: r.length }, (_, x) => r[r.length - 1 - x][y] || ".").join(""));
const GEAR = {
  spear: [".i.", ".im", "mim", ".m.", ...Array(17).fill(".o.")], staff: ["..o..", ".ooo.", "..o..", ...Array(13).fill("..o..")], wand: [".ggg.", "gGGgg", "gGggg", ".ggg.", ".yoy.", ...Array(12).fill("..o..")],
  shield: ["yqqqqqy", "qqqyqqq", "qqyyyqq", "qqqyqqq", "yqqqqqy", ".yqqqy.", "..yyy.."], basket: ["..ooo..", ".o...o.", "GxGwGxG", "wnwnwnw", "nwnwnwn", ".nwnwn."], bow: ["ww...", ".fw..", ".f.w.", ".f..w", ".f..w", ".f..w", ".f..w", ".f.w.", ".fw..", "ww..."], quiver: ["i.i.i", "xixix", "ooooo", "onnno", "ooooo", "ooooo", ".ooo."],
  logs: [".nn.nn.nn.", "noonoonoon", "nnnnnnnnnn", "noonoonoon", ".nn.nn.nn."],
};
const JOB = { farm: "hoe", forage: "basket", chop: "axe", build: "hammer", craft: "hammer", cook: "spoon", hunt: "bow", explore: "staff", fish: "rod" };
const CX = 17, FOOT = 30; // where the middle and the soles are in a picture of 34 by 32

const LOW = new Set(["tend", "search", "bind", "hunch"]), low = (view, frame, act) => view === "sit" || view === "work" && (LOW.has(act) || act === "lift" && frame % 2 === 0); // sitting or kneeling
const SEAT = { front: ["..pppppppppp..", "..kkkp..pkkk.."], side: ["...pppppp.....", "..kkkppppp...."] };
// What hands do that isn't a trade: [rows, x, y] from the shoulder, one for each frame
const HANDS = {
  hold: [[["aaaaahh"], 6, 1], [["aaaaahh"], 6, 2]], tend: [[["aaa..", "..aah", "..iii"], 6, 1], [["aaa..", ".aaah", "...ii"], 6, 2]], bind: [[["aaaaww", "...hww"], 6, 2], [["aaaah.", "...www"], 6, 2]],
  search: [[["aa...", ".aa..", "..aah"], 6, 1], [["aaa..", "..aa.", "...hh"], 6, 1]], push: [[["aaaaah", "", "aaaaah"], 6, 1], [["aaaaah", "", "aaaaah"], 7, 1]], struggle: [[["...hh", "..aa.", "aaa.."], 6, -1], [["aaaa.", "...hh"], 6, 2]],
  eat: [[["aaa.", "..hn"], 6, 2], [["..n", "..h", ".aa", "aa."], 7, -2]], give: [[["aaaah", "...oo", "...oo"], 6, 1], [["aaaahh", "....oo", "....oo"], 6, 1]], think: [[["..h", ".aa", "aa."], 6, 0], [["..h", ".aa", "aa."], 6, 0]],
  write: [[["aaaah"], 6, 1], [["aaa..", "...ah"], 6, 1]], shout: [[["...h", "..aa", "aaa."], 6, -1], [["...h", "..aa", "aaa."], 6, 0]], reel: [[["aa...", ".aaah"], 5, 0], [["aa...", ".aaah"], 5, 1]], hunch: [[["aa..", ".aah"], 6, 1], [["aa..", ".aah"], 6, 1]], kick: [[["haa."], 3, 1], [["haa."], 3, 1]],
};
const LEAN = { strike: [-1, 3, 0], hold: [1, 2], tend: [2, 2], bind: [2, 2], search: [3, 4], push: [2, 4], reel: [-4, -2], struggle: [-2, 2], kick: [0, -2], lift: [2, 0] };
function lean(g, k) { // the higher up, the further it leans. The feet stay where they are
  for (let y = 0; y < FOOT - 3; y++) { const d = Math.round(k * (FOOT - 3 - y) / 18); if (!d) continue; const r = g.p.slice(y * g.w, (y + 1) * g.w); for (let x = 0; x < g.w; x++) g.p[y * g.w + x] = r[x - d] ?? null; }
}
const RED = "#b3202c", DRY = "#7e1a2c";
function hurts(g, o, v, x, head, y, n) { // how it shows on them: 1 bruised, 2 bleeding, 3 badly hurt
  const dot = (i, j, c) => g.at(i, j) && g.set(i, j, c), side = v === "side", blue = mix(o.skin, -.42);
  if (v !== "back") { for (const [i, j] of side ? [[8, 7], [9, 7], [8, 6]] : [[4, 7], [5, 7], [3, 6]]) dot(x + i, head + j, blue); if (n > 1) for (const [i, j] of side ? [[10, 3], [10, 4], [9, 4], [8, 5]] : [[9, 3], [10, 4], [10, 5], [10, 6], [9, 8]]) dot(x + i, head + j, RED); }
  else if (n > 1) for (const [i, j] of [[8, 4], [8, 5], [9, 5]]) dot(x + i, head + j, RED);
  if (n > 1) for (const [i, j] of [[5, 2], [6, 2], [6, 3]]) dot(x + i, y + j, RED);
  if (n > 2) { for (const [i, j] of [[7, 1], [8, 1], [8, 2], [7, 2], [8, 3], [7, 4], [5, 3], [5, 4]]) dot(x + i, y + j, RED); for (const [i, j] of [[8, 5], [5, 5], [5, 6], [8, 7]]) dot(x + i, y + j, DRY); if (v === "front") for (const [i, j] of [[4, 4], [5, 8], [6, 8]]) dot(x + i, head + j, RED); }
}
function paint(o, view, frame, act) {
  const g = new Pix(34, 32), v = view === "work" ? "side" : view === "sit" || view === "lie" ? "front" : view, down = low(view, frame, act), S = SHAPE[v], swing = view === "walk", len = (o.len || 7) + (view === "lie" ? 1 : 0), step = view === "lie" ? frame % 2 : o.step && !down ? frame % 4 : 0, x = CX - 7, lift = view === "lie" ? 0 : step % 2;
  const s = { s: o.skin, h: o.skin, W: "#ffffff", e: o.eye, c: mix(o.skin, -.12), t: o.top, a: o.sleeve || mix(o.top, .12), b: o.belt || "#5b3a2a", y: "#f2c14e", p: o.legs, k: o.boots || "#46302c", v: o.apron, r: o.hair, q: o.cloth || "#b34a3a", m: "#b9c4d0", o: "#8a5a34", n: "#6b4226", i: "#fff6df", g: "#6ff0e0", G: "#d8fffa", w: "#d9a45a", f: "#a89a84", x: "#d8473a" };
  const rows = [S.top, S.arm]; if (len > 6) rows.push(S.arm); rows.push(S.belt); if (len > 5) rows.push(S.hem); const legs = o.skirt ? [v === "side" ? "...tttttttt..." : "..tttttttttt.."] : [S.legs[step]]; if (len > 7 || view === "lie") legs.push(o.skirt ? legs[0] : S.legs[step]); if (down) legs.splice(0, 9, ...SEAT[v].map(r => o.skirt ? r.replace(/p/g, "t") : r));
  const y = FOOT - rows.length - legs.length - (down ? 0 : 1) - lift, head = y - 9, hair = head - 2, gear = o.gear || [], W = g.w;
  const bag = o.bag === "backpack", bx = v === "side" ? x : x + 1;
  if (bag && v === "side") g.layer([".ooo", "oooo", "onno", "oooo", "oooo", ".ooo"], s, x, y - 1); if (bag && v === "front") g.layer(["..oooooooooo..", ".oooooooooooo.", ".oooooooooooo.", ".oooooooooooo.", ".oooooooooooo."], s, x, y - 1);
  if (gear.includes("bow") && v !== "back") g.layer(GEAR.quiver, s, v === "side" ? x : x + 10, y - 3, "ix");
  if (o.cut === "long" && v === "front") g.layer(["", "", "", "", "", "", "", ...HAIR.long.front.slice(7)], s, x, hair);
  if (view === "work" && act === "strike" && gear.includes("shield")) g.layer(GEAR.shield, s, x + 8, y, "y");
  g.layer([...rows, ...legs], s, x, y); if (!down) g.layer([S.feet[step]], s, x, FOOT - 1, "k"); if (o.skirt && lift) g.layer([S.feet[0]], s, x, FOOT - 1 - lift);
  if (o.apron && v !== "back") g.layer(Array(rows.length - 1).fill(v === "side" ? ".......vvv...." : "....vvvvvv...."), s, x, y + 1);
  if (o.wide) { if (v === "side") g.layer(Array(rows.length - 1).fill("...t......t..."), s, x, y + 1); else g.layer(["t............t", ...Array(rows.length - 3).fill("a............a"), "h............h"], s, x, y + 1); }
  if (o.plate) g.layer(v === "side" ? ["...mmmmmmmm...", "....mmmmmm....", "....mmmmmm...."] : ["..mmmmmmmmmm..", ".mmmmmmmmmmmm.", v === "back" ? "...mmmmmmmm..." : "...mmmyymmm..."], s, x, y - 1, "y");
  if (o.collar) g.layer([v === "side" ? "...qqqqqqqq..." : "..qqqqqqqqqq.."], s, x, y);
  const eyes = o.asleep ? HEAD[v].map((r, i) => i === 5 ? r.replace(/We/g, "ss") : i === 6 ? r.replace(/We/g, "cc") : r) : HEAD[v];
  g.layer(eyes, s, x, head, "eWc"); if (o.ears) g.layer(EARS[v], s, x, head + 4); if (o.tusks && v !== "back") g.layer([v === "side" ? ".........i...." : "....i....i...."], s, x, head + 8, "i");
  const over = o.cover && COVER[o.cover], full = o.cover && o.cover !== "hat" && o.cover !== "cap"; if (o.cut && !(full && o.cover !== "scarf")) g.layer(full ? [] : HAIR[o.cut][v], s, x, hair);
  if (o.beard && v !== "back") g.layer(BEARD[v], s, x, head + 7); if (over) g.layer(over[v], s, x, hair - (o.cover === "hat" ? 2 : o.cover === "cap" ? 1 : 0));
  if (o.cut !== "bald" && o.cover !== "hat" && o.cover !== "helm" || full && o.cover !== "helm") { const m = full || o.cover === "cap" ? s.q : s.r; for (const [i, j, k] of [[5, 1, .42], [6, 1, .42], [4, 2, .3], [3, 2, .42], [2, 3, .3], [8, 2, -.2], [10, 2, -.2], [11, 3, -.25], [7, 3, -.2]]) if (g.at(x + i, hair + j)) g.set(x + i, hair + j, mix(m, k)); }
  if (o.crown) g.layer(["y..y.yy.y..y", "yyyyyyyyyyyy"], s, x + 1, hair);
  if (v === "back") { if (gear.includes("bow")) g.layer(GEAR.quiver, s, x + 6, y - 2, "ix"); if (gear.includes("shield")) g.layer(GEAR.shield, s, x + 3, y, "y"); if (bag) g.layer(["..oooooooo..", ".oooooooooo.", ".onnooooono.", ".oooyyooooo.", ".oooooooooo.", "..oooooooo.."].map(r => r.slice(0, 12)), s, bx, y - 1, "y"); }
  if (o.hurt) hurts(g, o, v, x, head, y, o.hurt);
  if (o.bandage) { g.layer([v === "side" ? "..iiiiiiiiii.." : ".iiiiiiiiiiii."], s, x, head + 2, "i"); g.layer(["ii"], s, x + 5, y + 2, "i"); }
  if (o.tied) { const twist = v === "side" ? "....WNWWNW...." : "..WNWWNWWNWW..", cord = twist, w = { ...s, W: "#f0dca4", N: "#a5743a" }; for (let j = 1; j < rows.length - 1; j += 2) g.layer([cord], w, x, y + j, "WN"); if (v === "side") g.layer(["aa.", ".aa", ".WN"], w, x + 2, y + 1, "WN"); else g.layer(["N", "W"], w, x + 7, y + 2, "WN"); if (down || view === "lie") g.layer([cord], w, x, FOOT - 2, "WN"); }
  else if (view === "lie") { g.layer(["haaaa"], s, x - 2, y + (act === "dead" ? 0 : 1)); if (act === "dead") g.layer(["aaaah"], s, x + 11, y + 1); else g.layer(["aa.", ".ah"], s, x + 9, y + 1); }
  else if (view === "work" && act === "strike") { // blows: 0 drawn back, 1 struck, 2 on their guard
    const k = ["sword", "axe", "spear", "club"].find(k => gear.includes(k)), T = k && TOOLS[k], f = frame % 3;
    if (!k) g.layer(...(f === 0 ? [["haa.", ".aaa"], s, x + 3, y] : f === 1 ? [["aaaaahh", "....ahh"], s, x + 6, y] : [["...hh", "aaaah"], s, x + 6, y]));
    else if (f === 0 && k !== "spear") { g.layer(T, s, x + 13 - (T[0].length > 3 ? 1 : 0), y - 3 - T.length, "y"); g.layer(["......hh", "....aaa.", "..aaa...", "aaa....."], s, x + 7, y - 4); }
    else if (f === 2) { g.layer(["aaaah"], s, x + 6, y + 2); g.layer(T, s, x + 10 - (T[0].length > 3 ? 2 : 0), y + 3 - T.length + (k === "spear" ? 5 : 0), "y"); }
    else { const q = turn(T); g.layer(q, s, x + (f ? 10 : 5), y + 2 - (q.length >> 1), "y"); g.layer([f ? "aaah" : "aah"], s, x + 6, y + 1); if (f && k !== "spear") for (const [i, j] of [[13, -7], [15, -6], [16, -5], [17, -4], [18, -2], [18, -3]]) g.set(x + i, y + j, "#fff6df"); }
  }
  else if (view === "work" && act === "aim") { // 0 an arrow on the string, 1 drawn, 2 let go
    const f = frame % 3; g.layer(GEAR.bow.map(r => r.replace(/f/g, ".")), s, x + 12, y - 4, "w"); const hx = f === 1 ? x + 8 : x + 13, hy = y + 1; g.line(x + 13, y - 3, hx, hy, 1, "#f2ead0"); g.line(hx, hy, x + 13, y + 4, 1, "#f2ead0");
    if (f < 2) { g.line(hx, hy, hx + 8, hy, 1, s.o); g.set(hx + 9, hy, "#e8f0f6"); g.set(hx, hy, "#fff6df"); } g.layer(["aaaaaaaa"], s, x + 7, y + 2); g.set(x + 15, hy, s.h); g.layer(f === 1 ? ["aah"] : ["aaaaah"], s, x + 6, y + 1); if (f === 1 || f === 0) g.set(hx, hy, "#fff6df");
  }
  else if (view === "work" && act === "lift") { if (down) { g.layer(["aaa..", "..aah"], s, x + 6, y + 1); g.box(x + 11, FOOT - 6, 7, 6, "#c9a468"); } else { g.box(x + 9, y - 1, 7, 6, "#c9a468"); g.layer(["aaaaah"], s, x + 6, y + 3); } }
  else if (view === "work" && HANDS[act]) { const [r, i, j] = HANDS[act][frame % 2]; if (act === "kick" && frame % 2) g.layer(["pppppkk", "ppp..kk"], s, x + 6, FOOT - 5); g.layer(r, s, x + i, y + j, "iwo"); }
  else if (v === "side") { // the near arm, swinging or working
    const job = view === "work" && (act === "fight" ? ["sword", "axe", "spear", "club"].find(k => gear.includes(k)) : JOB[act]), up = job && frame % 2 === 0, tool = job && TOOLS[job], L = Math.max(2, rows.length - 2);
    if (job === "rod") { g.layer(["aaah"], s, x + 6, y + 2); g.line(x + 10, y + 1, x + 21, y - 9, 1, s.o); for (let j = y - 8; j < FOOT - 1 - (frame % 2); j++) g.set(x + 21, j, "#e8f4f6"); }
    else if (job === "bow") { g.layer(GEAR.bow, s, x + 10, y - 3, "wf"); g.layer(["aaaaah"], s, x + 6, y + 2); if (up) { g.line(x + 10, y + 1, x + 15, y + 1, 1, s.o); g.set(x + 16, y + 1, s.m); } }
    else if (tool) { if (up) { g.layer(["..h", ".aa", "aa.", "aa."], s, x + 7, y - 2); g.layer(tool, s, x + 7 + (tool[0].length > 3 ? 0 : 1), y - 1 - tool.length, "y"); } else { const q = turn(tool); g.layer(q, s, x + 11, y + 3 - (q.length >> 1), "y"); g.layer(["aaah"], s, x + 7, y + 2); } }
    else if (job === "basket") { g.layer(up ? ["aa..", "aaa.", ".aah"] : ["aa..", ".aa.", "..ah", "...h"], s, x + 6, y + 1); g.layer(GEAR.basket, s, x + 10, FOOT - 6, "Gx"); }
    else { const k = step === 1 ? 2 : step === 3 ? -2 : 0; for (let j = 0; j < L; j++) g.layer(["aa"], s, x + 6 + Math.round(k * j / L), y + 1 + j, j ? "a" : ""); g.layer(["hh"], s, x + 6 + k, y + 1 + L, "h"); }
  }
  if (view === "work" && LEAN[act]?.[frame]) lean(g, LEAN[act][frame]);
  if (view !== "work" && view !== "sit" && view !== "lie" && !o.tied) {
    const hx = v === "side" ? x + 10 : v === "back" ? x - 2 : x + 12; if (gear.includes("spear")) g.layer(GEAR.spear, s, hx, FOOT - 21 - lift, "i"); if (gear.includes("staff")) g.layer(GEAR.staff, s, hx - 1, FOOT - 16 - lift, "o"); if (gear.includes("wand")) g.layer(GEAR.wand, s, hx - 1, FOOT - 17 - lift, "gGy");
    if (gear.includes("shield") && v !== "back") g.layer(GEAR.shield, s, v === "side" ? x + 5 : x - 2, y + 1, "y"); if (gear.includes("sword") && v !== "back") g.layer(turn(TOOLS.sword).map(r => r), s, v === "side" ? x + 9 : x + 11, y + 2, "iy");
    if (!gear.includes("sword")) for (const k of ["axe", "club"]) if (gear.includes(k)) { g.layer(TOOLS[k], s, hx - 1, y - 2, "m"); break; }
    if (o.bag === "basket") g.layer(GEAR.basket, s, v === "side" ? x + 6 : v === "back" ? x - 4 : x + 11, y + 1 - (lift ? 0 : 0), "Gx"); if (o.logs) g.layer(GEAR.logs, s, x + 2, y - 3 + (v === "front" ? 5 : 0), "");
  }
  return g;
}
const folk = new Map();
// One picture of somebody: view is front, side, back or work. frame 0 to 3 is the step they are in, or 0 and 1 for working.
export function figure(o, view = "front", frame = 0, act = "") {
  const key = `${o.key}|${view}|${frame}|${act}`; let c = folk.get(key); if (c) return c; if (folk.size > 6000) folk.clear();
  const lie = view === "lie"; let p = paint(lie || o.tied ? { ...o, gear: [], bag: null, logs: false, asleep: act === "dead", skin: act === "dead" ? mix(o.skin, -.14) : o.skin } : o, view, frame, act);
  if (lie) { const q = new Pix(p.h, p.w); for (let y = 0; y < p.h; y++) for (let x = 0; x < p.w; x++) if (p.at(x, y)) q.set(y, p.w - 1 - x, p.at(x, y)); c = { c: q.bake(), ax: 20, ay: 25, tall: 16, wide: 26 }; folk.set(key, c); return c; } // on their back, with the head to the left
  if (o.asleep) for (let y = FOOT - (o.len || 7) + 1; y < p.h; y++) for (let x = 0; x < p.w; x++) p.set(x, y, null);
  let top = 0; while (top < p.h - 1 && p.p.slice(top * p.w, (top + 1) * p.w).every(q => !q)) top++; c = { c: p.bake(), ax: CX + 1, ay: FOOT + 1, tall: FOOT - top, wide: 14 }; folk.set(key, c); return c;
}

// ---- who looks like what. Children take after their parents ---------------------------------------------------
const seedOf = s => { let n = 7; for (const c of String(s)) n = Math.imul(n, 31) + c.charCodeAt(0) | 0; return n; }, one = (l, id, k) => l[Math.floor(hash(seedOf(id), k) * l.length)];
const LOOKS = {
  human: { skin: ["#f3c49a", "#f0b98d", "#d99a6c", "#b87a50", "#8f5a3c"], hair: ["#5e3a2a", "#8a4b2a", "#2f2430", "#c98a3a", "#a8552c", "#3f2f2a", "#e0b85a"], eye: ["#3a5a9a", "#4a6a3a", "#5b3826", "#33201c"], top: ["#4d7fb0", "#c0563a", "#b98a34", "#7d8f4e", "#3f8f8a", "#a4506a", "#6f6aa8"] },
  elf: { skin: ["#f9dcb8", "#f3cfa6", "#e6bd98"], hair: ["#f0dc8c", "#d8dce8", "#c8743a", "#8a5a3a"], eye: ["#2f8a5a", "#3a7ab0", "#7a5ab0"], top: ["#3f8a5a", "#6a9a4a", "#7f9fae", "#4a7a86", "#9aa04a"] },
  dwarf: { skin: ["#eeb088", "#dd9a74", "#c98660"], hair: ["#d0622a", "#a8431f", "#6e4028", "#3a2a2a", "#e0a03a"], eye: ["#4a5a7a", "#5b3826"], top: ["#8a3b3b", "#a8622f", "#6a5a86", "#54687a", "#7c6a3a"] },
  goblin: { skin: ["#8fbf3f", "#7fb04a", "#a3c24e", "#6fa050"], hair: ["#2a2420", "#4a3a2a"], eye: ["#e0c020", "#d8902a"], top: ["#5a4632", "#6b5236", "#4c4438"] },
  orc: { skin: ["#7fae5a", "#6b9a54", "#93ad62", "#5f8a62"], hair: ["#2f2a34", "#3a2a2a", "#5a4a4a"], eye: ["#a03a2a", "#b0802a", "#2a2a2a"], top: ["#8a6a48", "#6e5848", "#a08a5a", "#7a4a3a"] },
};
// p: id, race, sex, age, grown, old, role, bag, logs, and kin: the ids that the skin and the hair come from
export function looksOf(p) {
  const L = LOOKS[p.race] || LOOKS.human, id = p.id, child = p.age < (p.grown ?? 13), old = p.age > (p.old ?? 62), grey = p.age > (p.old ?? 62) - 14, f = p.sex === "f", [skinOf, hairOf] = p.kin || [id, id];
  const o = { skin: one(L.skin, skinOf, 1), hair: old ? "#e6e6ea" : grey && hash(seedOf(id), 9) > .4 ? "#a9a3a6" : one(L.hair, hairOf, 2), eye: one(L.eye, hairOf, 3), top: one(L.top, id, 4), legs: one(["#5a4a52", "#6a5a42", "#4a5262", "#7a5a44"], id, 5), gear: [], bag: p.bag || null, logs: !!p.logs };
  const tall = p.race === "elf" || p.race === "orc" ? 8 : p.race === "dwarf" ? 6 : p.race === "goblin" ? 5 : 7; o.len = child ? p.age < 6 ? 5 : p.age < 11 ? Math.min(6, tall) : Math.min(7, tall) : tall; if (child && p.race === "dwarf") o.len = 5;
  o.ears = p.race === "elf" || p.race === "goblin"; o.tusks = p.race === "orc" && !child || p.race === "goblin"; o.wide = !child && (p.race === "dwarf" || p.race === "orc"); o.asleep = !!p.asleep; o.step = !!p.step;
  o.cut = f ? one(p.race === "dwarf" || p.race === "orc" ? ["braids", "braids", "bun"] : ["long", "braids", "bun", "long"], id, 6) : p.race === "elf" ? "long" : old && p.race !== "orc" ? one(["bald", "short"], id, 6) : p.race === "orc" ? one(["short", "braids"], id, 6) : "short";
  o.skirt = f && hash(seedOf(id), 7) < .75; o.beard = !f && !child && p.race !== "elf" && (p.race === "dwarf" || old || p.age > 24 && hash(seedOf(id), 8) < .42);
  if (!child) switch (p.role) {
    case "farmer": if (f) { o.cover = "scarf"; o.cloth = one(["#efe0b8", "#e0a85a", "#cfd8dc"], id, 10); o.apron = "#ead9b0"; } else o.cover = "hat"; break;
    case "forager": if (f) o.apron = "#c9b98a"; else o.cover = "hat"; o.collar = true; o.cloth = "#7a9a4a"; break;
    case "smith": o.apron = "#6d4a3a"; o.sleeve = o.skin; break;
    case "builder": o.cover = "cap"; o.cloth = one(["#a8562f", "#5a6a8a", "#8a7a3a"], id, 10); break;
    case "hunter": o.cover = "hood"; o.cloth = "#4f7a44"; o.top = "#6d5a3a"; o.skirt = false; o.gear.push("bow"); break;
    case "trader": case "traveller": o.cover = "hood"; o.cloth = one(["#5a4a8c", "#8c3f4a", "#2f6a7a"], id, 10); o.top = mix(o.cloth, .2); break;
    case "fighter": o.cover = "helm"; o.plate = true; o.skirt = false; o.cloth = one(["#3f6fb0", "#b0403f", "#4a8a4a"], id, 10); o.gear.push("spear", "shield"); break;
    case "elder": o.collar = true; o.cloth = one(["#8c3f4a", "#5a4a8c", "#3f6a5a"], id, 10); o.gear.push("staff"); break;
    case "god": Object.assign(o, { top: "#fff3d0", sleeve: "#ffffff", belt: "#f2c14e", hair: "#ffd95e", cut: "long", skirt: true, crown: true, cover: null, beard: false }); o.gear.push("wand"); break;
  }
  if (p.arms) { // what they really carry, instead of what goes with their trade
    const mail = p.arms.includes("armour"); o.gear = [...o.gear.filter(k => !/bow|spear|shield/.test(k)), ...p.arms.filter(k => k !== "armour")];
    if (mail) { o.cover = "helm"; o.plate = true; o.skirt = false; } else if (o.plate) { o.plate = false; o.cover = null; }
  }
  o.hurt = p.hurt; o.tied = p.tied; o.bandage = p.bandage;
  if (p.side) { o.top = /guard/.test(p.side) ? "#3f6fb0" : "#b0403f"; o.cloth = mix(o.top, .2); o.apron = null; o.sleeve = null; }
  o.key = [o.skin, o.hair, o.eye, o.top, o.legs, o.cloth, o.cut, o.cover, o.len, +o.skirt, +!!o.beard, +o.ears, +o.tusks, +o.wide, o.apron, o.collar, o.plate, o.crown, o.gear, o.bag, +o.logs, +o.asleep, +o.step, o.hurt | 0, +!!o.tied, +!!o.bandage].join(); return o;
}

// ---- trees, rocks and crops ---------------------------------------------------------------------------------
const dab = (g, x, y, c) => { x = Math.round(x); y = Math.round(y); for (const [i, j] of [[0, 0], [1, 0], [2, 0], [1, 1], [0, -1]]) if (g.at(x + i, y + j)) g.set(x + i, y + j, c); };
function leaves(g, cs, base) { // clumps, back to front, lit from the top left
  const k = mix(base, -.42), lo = mix(base, -.2), hi = mix(base, .2), top = mix(base, .42);
  for (const [cx, cy, r] of cs) for (let y = Math.floor(cy - r - 1); y <= cy + r + 1; y++) for (let x = Math.floor(cx - r - 1); x <= cx + r + 1; x++) { const a = Math.atan2(y - cy, x - cx), d = Math.hypot(x - cx, y - cy) + Math.sin(a * Math.round(r * .9)) * .7; if (d <= r) g.set(x, y, d > r - 1.4 && a > -.5 && a < 2.4 ? k : base); }
  for (const [cx, cy, r] of cs) for (let n = 0; n < r * 2.2; n++) { const a = g.rnd() * 6.3, d = Math.sqrt(g.rnd()) * (r - 2), x = cx + Math.cos(a) * d, y = cy + Math.sin(a) * d, l = (x - cx + (y - cy) * 1.4) / r; dab(g, x, y, l < -.85 ? top : l < -.05 ? hi : l > .5 ? k : lo); } return g;
}
const WOOD = "#7e4a30", STONE = "#9a9aa8", MOSS = "#6f9a4a";
function trunk(g, x, y, w, h, c = WOOD, marks) { for (let j = 0; j < h; j++) { const f = j > h - 3 ? 1 : 0; for (let i = -f; i < w + f; i++) if (!g.at(x + i, y + j)) g.set(x + i, y + j, i < 1 ? mix(c, .25) : i > w - 2 ? mix(c, -.34) : marks && g.rnd() < .16 ? marks : c); } return g; }
const snowOn = (g, c = "#f4f8fc") => { for (let x = 0; x < g.w; x++) for (let y = 0, d = 0; y < g.h; y++) if (g.at(x, y) && !g.at(x, y - 1) && !d) { d = 1; for (let k = 0; k < 3 + (x * 7 % 3); k++) if (g.at(x, y + k)) g.set(x, y + k, k > 2 ? mix("#c8d8e8", 0) : c); y += 6; d = 0; } return g; };
const oak = (c, v) => { const q = [1.12, 1, 1.24][v % 3], m = n => Math.round(n * q), g = new Pix(m(42), m(48), 3 + v); leaves(g, [[21, 24, 14], [10, 26, 8], [32, 26, 8], [14, 32, 7], [27, 32, 7], [11, 17, 8], [31, 17, 8], [21, 11, 9], [20, 22, 8]].map(l => l.map(n => n * q)), c); return trunk(g, m(18), m(36), m(6), m(48) - m(36)); };
const birch = (c, v) => { const g = new Pix(32, 56, 5 + v); leaves(g, [[16, 26, 10], [9, 30, 6], [23, 29, 6], [16, 13, 8], [10, 19, 6], [22, 19, 6], [16, 7, 5]], c); return trunk(g, 14, 36, 4, 20, "#e8e4d8", "#4a4048"); };
function pine(c, v, snow) {
  const H = [60, 66, 54][v % 3], g = new Pix(34, H, 9 + v), n = 5; trunk(g, 15, H - 9, 5, 9); for (let t = n - 1; t >= 0; t--) { const y0 = Math.round(t * (H - 22) / n), h = 17, w = 6 + t * 2.5; for (let y = 0; y < h; y++) for (let x = -Math.ceil(w); x <= w; x++) { const r = w * (y + 1) / h, edge = Math.abs(x) - r + ((x * 3 + y) % 4 === 0 ? .8 : 0), saw = y > h - 4 && (x + 40) % 4 > h - y; if (edge > 0 || saw) continue; const l = x / w + (y / h - .5) * .7; g.set(17 + x, y0 + y, y > h - 4 ? mix(c, -.4) : l < -.35 ? mix(c, .22) : l > .35 ? mix(c, -.24) : (x * 5 + y * 3) % 11 === 0 ? mix(c, .2) : c); if (snow && y < h - 6 && x < r * .5 - 1 && (x + y) % 5) g.set(17 + x, y0 + y, x < 0 ? "#f6fafd" : "#d3e0ec"); } } return g;
}
function bare(v, snow) { const g = new Pix(40, 46, 21 + v), c = "#7a5a4a", limb = (x, y, a, l, w) => { const X = x + Math.cos(a) * l, Y = y + Math.sin(a) * l; g.line(x, y, X, Y, w, c); if (l > 5) { limb(X, Y, a - .35 - g.rnd() * .4, l * .7, Math.max(1, w - 1)); limb(X, Y, a + .35 + g.rnd() * .4, l * .68, Math.max(1, w - 1)); } }; trunk(g, 18, 30, 5, 16, c); limb(18, 31, -1.57, 10, 4); limb(19, 34, -.7, 8, 2); limb(18, 33, -2.5, 8, 2); return snow ? snowOn(g) : g; }
const rock = (w, h, c, v = 0) => { const g = new Pix(w, h, 31 + v); g.oval(w / 2 - .5, h * .58, w / 2 - .5, h * .55, c); g.oval(w * .36, h * .4, w * .28, h * .38, mix(c, .06)); g.rect(0, h - 1, w, 1, null); g.line(w * .6, h * .35, w * .7, h * .7, 1, mix(c, -.34)); g.line(w * .7, h * .7, w * .62, h * .85, 1, mix(c, -.34)); return g; };
const ore = c => { const g = rock(26, 20, "#8b8794"); for (const [x, y] of [[6, 7], [12, 5], [16, 11], [8, 13], [20, 9], [13, 15]]) g.rect(x, y, 3, 2, c).set(x, y, mix(c, .5)).set(x + 2, y + 1, mix(c, -.35)); return g; };
const sprout = (g, x, y, c, h = 3) => g.line(x, y, x, y - h, 1, c).set(x - 1, y - h, mix(c, .25)).set(x + 1, y - h + 1, c);
const CROP = {
  wheat: n => { const g = new Pix(16, 20, 41); for (let r = 0; r < 3; r++) for (let i = 0; i < 6; i++) { const x = 1 + i * 2.6 + r % 2, y = 9 + r * 5; if (n === 1) { if (i % 2) sprout(g, x, y, "#6fae44", 2); } else if (n === 4) g.line(x, y, x, y - 2, 1, i % 2 ? "#d9b860" : "#b08a3e"); else { const c = n === 2 ? "#7aa843" : "#e0ac3a"; g.line(x, y, x, y - 7, 1, mix(c, -.22)); g.rect(x, y - 9, 2, 4, c).set(x, y - 9, mix(c, .45)).set(x + 1, y - 6, mix(c, -.25)); } } return g; },
  cabbages: n => { const g = new Pix(16, 16, 42); for (const [x, y] of [[4, 4], [11, 4], [4, 11], [11, 11]]) { if (n === 1) sprout(g, x, y + 2, "#6fae44", 2); else if (n === 4) g.rect(x - 1, y + 1, 3, 1, "#5d8a3f"); else { g.oval(x, y, n === 2 ? 2.3 : 3.6, n === 2 ? 2 : 3.2, "#5fa04a"); if (n === 3) g.oval(x, y - .4, 2, 1.8, "#a9d86a"); } } return g; },
  roots: n => { const g = new Pix(16, 17, 43); for (const [x, y] of [[4, 7], [11, 7], [4, 15], [11, 15]]) { if (n === 4) { g.rect(x - 1, y - 1, 3, 1, "#5a3a28"); continue; } if (n === 1) { sprout(g, x, y - 1, "#6fae44", 2); continue; } if (n === 3) g.rect(x - 1, y - 2, 3, 2, "#e8823a").set(x - 1, y - 2, "#ffc080"); for (const k of [-2, 0, 2]) g.line(x, y - 2, x + k, y - (n === 2 ? 4 : 6), 1, k ? "#4f9040" : "#7fc050"); } return g; },
  "berry bush": n => { if (n === 1) { const g = new Pix(20, 14, 44); for (const [a, b] of [[4, 3], [8, 1], [12, 2], [16, 4]]) g.line(10, 13, a, b, 1, "#7a5a4a"); return g; } const g = leaves(new Pix(22, 17, 44), [[7, 10, 6], [15, 10, 6], [11, 7, 6], [11, 11, 5]], n === 4 ? "#5f9a45" : "#3f8a4a"); if (n === 3) for (const [x, y] of [[5, 7], [10, 4], [14, 8], [8, 11], [17, 11], [12, 13], [4, 12]]) g.rect(x, y, 2, 2, "#c8344a").set(x, y, "#ff9a9a"); return g; },
};
const shroom = (g, x, y, c) => { for (let j = 0; j < 7; j++) for (let i = 0; i < 11; i++) if (Math.hypot((i - 5) / 5.6, (j - 6) / 6) < 1) g.set(x + i, y + j, (i === 3 && j === 3 || i === 7 && j === 4 || i === 4 && j === 3) ? "#fbe9c8" : j > 5 ? mix(c, -.4) : i < 4 && j < 4 ? mix(c, .25) : c); g.box(x + 3, y + 7, 5, 4, "#f0dfba"); return g; };

// ---- animals, all facing right. frame moves the legs --------------------------------------------------------
function beast({ w, h, body, belly, leg = 5, bw, bh, hx = 0, hy = 0, hr = 3.5, snout = 3, ear = 2, tail = "", mane, horns, eye = "#241820", spots, wool, c2 }, f) {
  const g = new Pix(w, h), L = h - leg, by = L - bh / 2, bx = 3 + bw / 2, k = c2 || mix(body, -.3), s = f % 4 === 1 ? 1 : f % 4 === 3 ? -1 : 0;
  for (const [x, d] of [[bx - bw / 2 + 2, s], [bx + bw / 2 - 3, -s]]) { g.rect(x + 2 - d, L - 2, 2, leg + 2, mix(k, -.2)); g.rect(x + d, L - 2, 2, leg + 2, k); }
  if (tail === "long") g.line(3, by - 1, 0, by + 4, 1, k); else if (tail === "bushy") g.oval(2.5, by - 1, 3, 2, body); else if (tail === "up") g.line(3, by - 1, 1, by - 5, 2, body); else if (tail === "stub") g.rect(1, by - 2, 2, 2, mix(body, .5));
  if (wool) for (const [x, y, r] of [[bx - bw * .3, by, bh * .52], [bx + bw * .3, by, bh * .52], [bx, by - 1, bh * .6]]) g.oval(x, y, r + 1, r, body); else g.oval(bx, by, bw / 2, bh / 2, body); if (belly) g.oval(bx, by + bh * .3, bw * .36, bh * .16, belly); if (spots) for (const [x, y] of spots) g.rect(bx + x, by + y, 2, 2, spots.c || mix(body, .5));
  const X = bx + bw / 2 + hx, Y = by - hy, hc = c2 && wool ? c2 : body; if (hy > 2) g.line(bx + bw / 2 - 2, by, X - 1, Y, 3, body); if (mane) g.line(X - 3, Y - 3, bx + bw / 2 - 4, by - bh / 2, 2, mane); g.oval(X, Y, hr, hr * .9, hc); g.rect(X + hr - 1, Y, snout, 2, mix(hc, wool ? .1 : .18)).set(X + hr + snout - 2, Y, "#241820"); g.set(X + 1, Y - 1, eye); g.rect(X - 2, Y - hr - ear + 1, 2, ear, mix(hc, -.15)); if (ear > 2) g.rect(X + 1, Y - hr - ear + 2, 1, ear - 1, hc);
  if (horns) { g.line(X - 1, Y - hr, X - 3, Y - hr - 5, 1, horns).line(X - 3, Y - hr - 3, X - 6, Y - hr - 5, 1, horns).line(X + 1, Y - hr, X + 3, Y - hr - 5, 1, horns).line(X + 3, Y - hr - 3, X + 5, Y - hr - 4, 1, horns); } return g;
}
const BEAST = {
  deer: { w: 32, h: 30, body: "#b8733e", belly: "#e8c896", leg: 8, bw: 17, bh: 9, hx: 2, hy: 7, hr: 3.2, tail: "stub", horns: "#e8d3a8", spots: [[-4, -3], [0, -2], [-1, 0], [4, -3]] }, sheep: { w: 25, h: 19, body: "#efe6d2", c2: "#5a4a4e", leg: 4, bw: 15, bh: 10, hx: 1, hy: 1, hr: 2.8, snout: 2, wool: true }, rabbit: { w: 14, h: 13, body: "#b8a08a", leg: 2, bw: 7, bh: 5, hx: 0, hy: 2, hr: 2.2, snout: 1, ear: 4, tail: "stub" },
  wolf: { w: 31, h: 20, body: "#7b8090", belly: "#c4c6cc", leg: 6, bw: 17, bh: 8, hx: 2, hy: 3, hr: 3.4, snout: 4, ear: 3, tail: "bushy", eye: "#ffd23f" }, dog: { w: 24, h: 17, body: "#c98a4a", belly: "#f0dcb4", leg: 5, bw: 12, bh: 6, hx: 1, hy: 3, hr: 3, snout: 3, tail: "up" }, cow: { w: 42, h: 29, body: "#e9dccb", leg: 7, bw: 26, bh: 13, hx: 3, hy: 2, hr: 4.5, snout: 4, tail: "long", spots: Object.assign([[-8, -4], [-6, -3], [-7, -1], [2, -3], [4, -2], [3, 0]], { c: "#8a4a34" }) },
  pig: { w: 27, h: 17, body: "#eea69a", leg: 4, bw: 17, bh: 10, hx: 1, hy: 0, hr: 3.6, snout: 2 }, horse: { w: 44, h: 36, body: "#9a5a38", leg: 11, bw: 24, bh: 11, hx: 3, hy: 10, hr: 4, snout: 4, ear: 3, tail: "long", mane: "#3a2430" }, boar: { w: 28, h: 18, body: "#6a4e44", leg: 4, bw: 17, bh: 10, hx: 1, hy: 0, hr: 3.8, snout: 4, tail: "stub" }, bear: { w: 40, h: 27, body: "#6e4632", leg: 6, bw: 25, bh: 15, hx: 2, hy: 1, hr: 5, snout: 3 },
};
// The horned giant, about three times as tall as a person, facing right. f: 0 to 3 walking, 4 club raised, 5 club on the ground, 6 head thrown back
function giant(f) {
  const g = new Pix(74, 78, 91), skin = "#8f8f7a", dark = "#73735f", fur = "#5b4030", horn = "#ece0bf", step = f === 1 ? 3 : f === 3 ? -3 : 0, X = 34, up = f === 4, down = f === 5, cry = f === 6, lean = down ? 5 : up ? -2 : 0, B = X + lean;
  for (const [x, d, c] of [[X + 7, -step, dark], [X - 8, step, skin]]) { g.line(x, 52, x + d, 70, 9, c); g.oval(x + d + 6, 75, 8, 3, c); g.rect(x + d - 1, 66, 11, 3, fur); } // legs, with fur around the shins
  const club = (x0, y0, x1, y1) => { g.line(x0, y0, x1, y1, 4, WOOD); const n = 9; for (let i = 0; i <= n; i++) { const k = .45 + i / n * .55; g.oval(x0 + (x1 - x0) * k + 1, y0 + (y1 - y0) * k, 2 + i * .42, 2 + i * .42, WOOD); } for (const [k, o] of [[.72, -4], [.86, 4], [.98, -5]]) g.oval(x0 + (x1 - x0) * k + 1, y0 + (y1 - y0) * k + o, 1.4, 1.4, "#c9c9d2"); };
  g.line(B + 10, 27, B + (up ? 15 : down ? 20 : 15), up ? 12 : down ? 42 : 44, 6, dark); // the arm behind
  g.oval(B, 38, 15, 17, skin); g.oval(B + 2, 43, 10, 9, mix(skin, .14)); g.oval(B, 27, 17, 9, skin); // belly and shoulders
  g.rect(B - 14, 50, 28, 9, fur); for (let i = 0; i < 9; i++) g.rect(B - 14 + i * 3.1, 59, 2, 1 + (i * 7) % 4, fur); g.rect(B - 14, 49, 28, 2, "#c79a4a"); g.line(B - 13, 24, B + 12, 48, 2, fur);
  const hx = B + (cry ? 1 : 6), hy = cry ? 13 : 16; g.oval(hx, hy, 8, 8, skin); g.oval(hx + 4, hy + 4, 5, 4, mix(skin, .1)); // head
  g.line(hx - 5, hy - 4, hx - 12, hy - 7, 3, horn).line(hx - 12, hy - 7, hx - 13, hy - 14, 2, horn).line(hx + 4, hy - 6, hx + 10, hy - 9, 3, horn).line(hx + 10, hy - 9, hx + 13, hy - 15, 2, horn);
  g.rect(hx + 2, hy - 2, 3, 2, "#ffcf3f").rect(hx + 4, hy - 2, 1, 2, "#6a1a14").rect(hx + 1, hy - 4, 6, 1, dark); if (cry) g.oval(hx + 6, hy + 4, 3, 3, "#4a1a1a"); else g.rect(hx + 2, hy + 5, 7, 1, "#4a3a34").rect(hx + 3, hy + 3, 1, 2, "#fff6df").rect(hx + 7, hy + 3, 1, 2, "#fff6df");
  const [ax, ay] = up ? [B - 12, 9] : down ? [B + 16, 48] : [B - 17, 46]; if (up) club(ax + 1, ay, ax - 6, -14 + 16); else if (down) club(ax, ay, 70, 70); else club(ax + 1, ay + 2, ax - 7, 70);
  if (up) club(ax - 2, ay + 2, B + 18, 4); g.line(B - 13, 26, ax, ay, 7, skin); g.oval(ax + 3, ay + 1, 4.5, 4, skin); return g; // the arm and hand in front
}
const chicken = f => { const g = new Pix(13, 12); g.oval(5, 6, 4.4, 3.4, "#f4ead6"); g.rect(0, 2, 2, 4, "#d8c8b0"); g.oval(9.5, 3.5, 2.2, 2.2, "#f4ead6"); g.rect(9, 0, 2, 1, "#d8473a").set(10, 3, "#241820").set(12, 4, "#f0a23a").set(10, 6, "#d8473a"); g.rect(4 + f % 2, 9, 1, 3, "#f0a23a").rect(7 - f % 2, 9, 1, 3, "#f0a23a"); return g; };

// ---- old ruins ------------------------------------------------------------------------------------------------
function masonry(g, x, y, w, h, c = STONE) { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const r = Math.floor(j / 5), u = i + (r % 2) * 5; g.set(x + i, y + j, j % 5 === 4 || u % 10 === 9 ? mix(c, -.4) : j % 5 === 0 ? mix(c, .25) : hash(r + x, Math.floor(u / 10)) > .7 ? mix(c, -.12) : c); } return g; }
const moss = (g, n) => { for (let i = 0, k = 0; k < n && i < 400; i++) { const x = Math.floor(g.rnd() * g.w), y = Math.floor(g.rnd() * g.h); if (g.at(x, y) && (!g.at(x, y - 1) || g.rnd() < .06)) { dab(g, x - 1, y, MOSS); dab(g, x, y + 1, mix(MOSS, -.25)); k++; } } return g; };
const column = (g, x, y, h) => { g.box(x - 2, y + h - 3, 10, 3, STONE); for (let j = 0; j < h - 3; j++) for (let i = 0; i < 6; i++) g.set(x + i, y + j, i === 0 ? mix(STONE, .35) : i === 5 ? mix(STONE, -.35) : i % 2 ? mix(STONE, -.1) : mix(STONE, .12)); return g; };
const chew = (g, n) => { for (let i = 0; i < n; i++) { const x = Math.floor(g.rnd() * g.w); let y = 0; while (y < g.h && !g.at(x, y)) y++; const d = 2 + g.rnd() * 5 | 0; for (let j = 0; j < d; j++) for (let k = 0; k < 4; k++) if (y + j < g.h * .55) g.set(x + k, y + j, null); } return g; };
const spark = (g, pts, c = "#d6fffb") => { for (const [x, y] of pts) g.set(x, y, "#ffffff").set(x - 1, y, c).set(x + 1, y, c).set(x, y - 1, c).set(x, y + 1, c); return g; };
const RUINS = {
  "broken tower": () => { const g = new Pix(72, 84, 51); masonry(g, 6, 12, 60, 72); for (let j = 12; j < 84; j++) for (let i = 0; i < 9; i++) { const l = g.at(6 + i, j), r = g.at(57 + i, j); if (l) g.set(6 + i, j, mix(l, .16 - i * .015)); if (r) g.set(57 + i, j, mix(r, -.08 - i * .03)); } chew(g, 26); g.rect(30, 62, 13, 22, "#33283a").rect(32, 59, 9, 3, "#33283a"); for (const x of [16, 50]) g.rect(x, 38, 5, 10, "#33283a"); return moss(g, 34); },
  "fallen arch": () => { const g = new Pix(80, 46, 52); masonry(g, 4, 6, 14, 40); masonry(g, 58, 18, 14, 28); masonry(g, 14, 2, 24, 10); for (const [x, y] of [[42, 37], [30, 40], [50, 41]]) g.box(x, y, 9, 6, STONE); chew(g, 8); return moss(g, 20); },
  "standing stones": () => { const g = new Pix(72, 46, 53); for (const [x, y, w, h] of [[3, 12, 11, 30], [22, 2, 12, 38], [43, 8, 11, 36], [60, 16, 10, 28]]) { g.box(x, y, w, h, "#8d8b99"); g.set(x, y, null).set(x + w - 1, y, null).set(x + w - 1, y + 1, null); g.line(x + 3, y + 8, x + 6, y + 14, 1, mix("#8d8b99", -.34)); g.rect(x + 1, y + 1, 1, h - 3, mix("#8d8b99", .24)); } return moss(g, 18); },
  "cracked statue": () => { const g = new Pix(30, 58, 54); g.box(3, 48, 24, 10, STONE); g.box(6, 44, 18, 4, STONE); g.oval(15, 34, 8, 12, STONE); g.oval(15, 18, 7, 9, STONE); g.oval(15, 7, 5, 6, mix(STONE, .06)); g.rect(12, 6, 2, 1, "#4a4658").rect(17, 6, 2, 1, "#4a4658"); g.line(19, 3, 13, 22, 1, "#5b5a6c").line(13, 22, 18, 38, 1, "#5b5a6c"); return moss(g, 12); },
  "overgrown temple": () => { const g = new Pix(144, 88, 55); masonry(g, 6, 78, 132, 10); masonry(g, 12, 72, 120, 6); g.rect(20, 34, 104, 38, "#3a3044"); for (const x of [18, 40, 62, 84, 106, 120]) column(g, x, 30, 42); masonry(g, 12, 22, 120, 9); for (let y = 0; y < 22; y++) for (let x = 0; x < 120; x++) if (Math.abs(x - 60) < y * 2.8 + 3) g.set(12 + x, y, y > 19 ? mix(STONE, -.3) : x < 60 ? mix(STONE, .15) : mix(STONE, -.08)); chew(g, 14); leaves(g, [[14, 26, 9], [128, 32, 10], [118, 20, 7], [60, 6, 6], [24, 78, 7], [104, 80, 8]], "#4a8a45"); return moss(g, 50); },
  "sealed vault": () => { const g = new Pix(62, 50, 56); masonry(g, 2, 6, 58, 44); g.box(14, 14, 34, 36, "#6f6d7e"); g.oval(31, 32, 11, 11, "#8a7a52"); g.oval(31, 32, 5, 5, "#d9b85a"); for (const [x, y] of [[31, 19], [31, 45], [18, 32], [44, 32]]) g.rect(x - 1, y - 1, 3, 3, "#6ff0e0"); return moss(g, 20); },
  "dry fountain": () => { const g = new Pix(50, 36, 57); g.oval(24.5, 25, 24, 10, STONE); g.oval(24.5, 22, 20, 7, "#6d6a7a"); g.oval(24.5, 23, 17, 5, "#8a8272"); column(g, 22, 6, 18); g.oval(24.5, 8, 10, 4, STONE); g.line(8, 24, 16, 32, 1, "#5b5a6c"); return moss(g, 14); },
  "shattered dome": () => { const g = new Pix(110, 58, 58); masonry(g, 5, 38, 100, 20); for (let y = 0; y < 40; y++) for (let x = 0; x < 100; x++) { const d = Math.hypot((x - 50) / 48, (y - 40) / 38); if (d < 1 && !(d < .8 && x > 40 && x < 74 && y > 8)) g.set(5 + x, y, x % 12 === 0 ? mix("#5f8f86", -.3) : d > .93 ? mix("#5f8f86", .25) : x < 40 ? mix("#5f8f86", .1) : "#5f8f86"); else if (d < .8 && y < 39) g.set(5 + x, y, "#33283a"); } chew(g, 12); for (const [x, y] of [[60, 50], [74, 52], [20, 52]]) g.box(x, y, 8, 6, "#5f8f86"); return moss(g, 30); },
  "stone tablet": () => { const g = new Pix(20, 26, 59); g.box(2, 2, 16, 20, "#8d8b99"); g.set(2, 2, null).set(17, 2, null); for (let y = 6; y < 18; y += 3) for (let x = 5; x < 15; x += 1 + (x * y) % 3) g.set(x, y, "#4a4658"); g.box(0, 21, 20, 5, STONE); return moss(g, 5); },
  "broken columns": () => { const g = new Pix(56, 40, 60); column(g, 4, 4, 34); column(g, 24, 16, 22); g.box(36, 30, 18, 7, STONE); for (let x = 38; x < 54; x += 3) g.rect(x, 31, 1, 5, mix(STONE, -.2)); return moss(chew(g, 5), 14); },
  "glowing relic": () => { const g = new Pix(22, 26, 61); g.box(3, 18, 16, 8, STONE); g.box(6, 15, 10, 4, STONE); g.oval(10.5, 8, 6, 7, "#4ad8d0"); g.oval(10.5, 7, 3, 3.6, "#d8fffa"); return spark(g, [[2, 4], [19, 9], [17, 2]]); },
  "buried door": () => { const g = new Pix(48, 32, 62); g.oval(24, 26, 24, 14, "#8a6a45"); masonry(g, 9, 4, 30, 24); g.rect(15, 9, 18, 19, "#5b4650"); g.box(16, 10, 8, 18, "#6f6d7e"); g.box(24, 10, 8, 18, "#6f6d7e"); g.set(22, 19, "#d9b85a").set(25, 19, "#d9b85a"); g.oval(10, 28, 10, 5, "#a07a4e"); g.oval(37, 28, 10, 5, "#a07a4e"); return moss(g, 12); },
  "ruined wall": () => { const g = new Pix(64, 34, 63); masonry(g, 1, 4, 62, 30); chew(g, 22); g.rect(1, 4, 0, 0, null); return moss(g, 24); },
  "ancient machine": () => { const g = new Pix(62, 50, 64); g.box(4, 20, 54, 28, "#8a6a4a"); g.oval(18, 24, 13, 13, "#b98a3e"); g.oval(18, 24, 6, 6, "#5b4650"); g.oval(42, 30, 10, 10, "#c79a4a"); g.oval(42, 30, 4, 4, "#5b4650"); for (let a = 0; a < 6.3; a += .785) { g.rect(17 + Math.cos(a) * 14, 23 + Math.sin(a) * 14, 3, 3, "#b98a3e"); } g.box(48, 4, 6, 18, "#6f6d7e"); g.rect(30, 14, 4, 6, "#6ff0e0"); return moss(g, 14); },
  "old altar": () => { const g = new Pix(38, 24, 65); g.box(1, 4, 36, 6, mix(STONE, .1)); masonry(g, 5, 10, 28, 14); g.oval(19, 16, 4, 4, "#8a3b46"); return moss(g, 10); },
  "fallen soldier": () => { const g = new Pix(32, 14, 66); g.oval(5, 7, 4, 4, "#e9e2cc"); g.rect(3, 6, 2, 2, INK); g.box(9, 4, 11, 7, "#8f95a6"); g.line(20, 6, 30, 4, 2, "#e9e2cc").line(20, 9, 29, 11, 2, "#e9e2cc"); g.line(10, 12, 24, 13, 1, "#b9c4d0"); return moss(g, 4); },
  "mosaic floor": () => { const g = new Pix(56, 40, 67), cs = ["#c4574a", "#3f78b8", "#e0b85a", "#d8d0c0", "#5f8f86"]; for (let y = 0; y < 40; y++) for (let x = 0; x < 56; x++) { const X = x >> 2, Y = y >> 2, d = Math.round(Math.hypot(X - 6.5, (Y - 4.5) * 1.3)); if (hash(X, Y) < .14) continue; g.set(x, y, x % 4 === 3 || y % 4 === 3 ? "#6d6a7a" : cs[d % 5]); } return g; },
  "sunken stairway": () => { const g = new Pix(54, 40, 68); masonry(g, 0, 0, 54, 40); for (let i = 0; i < 6; i++) g.rect(8, 5 + i * 5, 38, 5, mix("#8d8b99", -.12 * (5 - i))).rect(8, 5 + i * 5, 38, 1, mix("#8d8b99", .25 - .12 * (5 - i))); g.rect(8, 3, 38, 4, "#241820"); return moss(g, 18); },
  "collapsed bridge": () => { const g = new Pix(110, 30, 69); masonry(g, 0, 6, 30, 22); masonry(g, 84, 8, 26, 20); g.box(36, 18, 12, 8, STONE); g.box(62, 20, 10, 8, STONE); return moss(chew(g, 10), 20); },
  "old paved road": () => { const g = new Pix(48, 32, 70); masonry(g, 0, 0, 48, 32, "#8d8b99"); return moss(g, 20); },
};

// ---- things in houses and on the square -----------------------------------------------------------------------
const OAKEN = "#99592f";
function planksOn(g, x, y, w, h, c = OAKEN, up = false) { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) g.set(x + i, y + j, (up ? i : j) % 5 === 4 ? mix(c, -.34) : (up ? i : j) % 5 === 0 ? mix(c, .2) : c); return g; }
function table(w, h, c = OAKEN) { const g = new Pix(w, h); g.rect(2, h - 7, 3, 7, mix(c, -.3)).rect(w - 5, h - 7, 3, 7, mix(c, -.4)); planksOn(g, 0, 0, w, h - 9, mix(c, .12)); g.rect(0, h - 9, w, 3, mix(c, -.22)); return g; }
const flame = (g, cx, y0, f, q = 1) => { for (let y = 0; y < 14 * q; y++) for (let x = -7; x < 8; x++) { const w = (y + 1) / (14 * q) * 6 * q * (y > 11 * q ? .8 : 1), d = Math.abs(x - Math.sin(y * .7 + f * 2) * 1.4); if (d < w) g.set(cx + x, y0 + y, d < w * .3 && y > 7 * q ? "#fff6c4" : d < w * .62 && y > 4 * q ? "#ffd23f" : "#f4762a"); } return g; };
const bed = (w, c, two) => { const g = new Pix(w, 34); g.box(0, 0, w, 6, OAKEN); g.rect(0, 5, w, 29, OAKEN).rect(1, 5, w - 2, 26, "#f4ead2"); for (const x of two ? [2, w / 2 + 1] : [2]) g.box(x, 7, two ? w / 2 - 3 : w - 4, 6, "#ffffff"); g.rect(1, 15, w - 2, 16, c).rect(1, 15, w - 2, 2, mix(c, .4)); for (let y = 19; y < 31; y += 5) g.rect(1, y, w - 2, 1, mix(c, -.16)); g.rect(w - 2, 15, 1, 16, mix(c, -.3)); g.box(0, 31, w, 3, OAKEN); return g; };
const jars = (g, x, y, n) => { const cs = ["#c4574a", "#7fa04a", "#e0a83a", "#5a86b0"]; for (let i = 0; i < n; i++) g.rect(x + i * 4, y, 3, 4, cs[(i + y) % 4]).set(x + i * 4, y, mix(cs[(i + y) % 4], .5)).set(x + i * 4 + 1, y - 1, "#e9dcc0"); return g; };
const THINGS = {
  statue: () => RUINS["cracked statue"](), "notice board": () => { const g = new Pix(28, 26); g.rect(3, 4, 3, 22, WOOD).rect(22, 4, 3, 22, WOOD); g.box(0, 2, 28, 15, OAKEN); for (const [x, y, w, h] of [[3, 5, 7, 8], [12, 4, 6, 6], [19, 6, 6, 8], [12, 11, 6, 4]]) { g.rect(x, y, w, h, "#f4ead0"); for (let j = 1; j < h - 1; j += 2) g.rect(x + 1, y + j, w - 2, 1, "#a89a84"); } g.rect(0, 0, 28, 3, mix(WOOD, .1)); return g; },
  "single bed": () => bed(16, "#5a86b0"), "double bed": () => bed(30, "#b34a3a", true), "straw sleeping mat": () => { const g = new Pix(16, 28, 71); g.rect(0, 0, 16, 28, "#d9b860"); for (let i = 0; i < 50; i++) g.rect(g.rnd() * 14, g.rnd() * 28, 3, 1, i % 2 ? "#b98f3e" : "#f0d68a"); g.box(2, 2, 12, 5, "#f4ead2"); return g; },
  "baby's cradle": () => { const g = new Pix(14, 13); g.box(1, 2, 12, 8, OAKEN); g.rect(3, 3, 8, 5, "#cfe0ee"); g.rect(0, 10, 14, 2, mix(OAKEN, -.3)); return g; }, "dining table": () => { const g = table(30, 21); g.rect(6, 3, 5, 3, "#e9dcc0").rect(19, 4, 5, 3, "#e9dcc0").rect(14, 2, 3, 4, "#d9a45a"); return g; }, "feasting table": () => { const g = table(72, 24); for (let x = 5; x < 66; x += 12) g.rect(x, 4, 6, 3, "#e9dcc0"); return g; },
  bench: () => { const g = new Pix(27, 9); g.rect(2, 4, 3, 5, mix(OAKEN, -.35)).rect(22, 4, 3, 5, mix(OAKEN, -.35)); g.box(0, 0, 27, 5, OAKEN); return g; }, stool: () => { const g = new Pix(10, 10); g.rect(1, 4, 2, 6, mix(OAKEN, -.35)).rect(7, 4, 2, 6, mix(OAKEN, -.35)); g.oval(4.5, 3, 5, 3, OAKEN); return g; },
  "wooden chest": () => { const g = new Pix(15, 13); g.box(0, 0, 15, 6, mix(OAKEN, .12)); g.box(0, 6, 15, 7, OAKEN); g.rect(2, 0, 2, 13, "#8f95a6").rect(11, 0, 2, 13, "#8f95a6").rect(6, 5, 3, 3, "#f2c14e"); return g; }, "shelf with jars": () => { const g = new Pix(16, 26); g.box(0, 0, 16, 26, OAKEN); for (const y of [3, 11, 19]) { g.rect(2, y, 12, 6, "#4a2f2a"); jars(g, 2, y + 2, 3); } return g; },
  "stone hearth with a fire": f => { const g = new Pix(30, 32); masonry(g, 0, 8, 30, 24); masonry(g, 6, 0, 18, 8); g.box(0, 7, 30, 4, mix(STONE, .12)); g.rect(7, 14, 16, 15, "#33222a"); g.rect(9, 27, 12, 2, WOOD); flame(g, 15, 15, f, .9); return g; }, "cooking pot": () => { const g = new Pix(15, 16); g.line(1, 1, 3, 15, 1, WOOD).line(13, 1, 11, 15, 1, WOOD).rect(1, 1, 13, 1, WOOD); g.oval(7, 8, 5, 4, "#4a4a58"); g.rect(4, 5, 7, 1, "#c98d52"); return g; },
  barrel: () => { const g = new Pix(12, 15); for (let y = 0; y < 15; y++) for (let x = 0; x < 12; x++) { if ((y < 1 || y > 13) && (x < 1 || x > 10)) continue; g.set(x, y, y < 3 ? y === 1 && x > 1 && x < 10 ? "#7e4a30" : "#c98d52" : y === 5 || y === 11 ? "#8f95a6" : x < 3 ? "#b8733e" : x > 8 ? "#6b3d28" : x % 3 ? OAKEN : "#7e4a30"); } return g; }, "grain sacks": () => { const g = new Pix(17, 16); for (const [x, y] of [[4.5, 10], [12, 10], [8, 5]]) { g.oval(x, y, 4.6, 5.2, "#d9b98a"); g.rect(x - 1, y - 6, 3, 2, "#a8845a"); } return g; },
  "spinning wheel": () => { const g = new Pix(18, 18); g.oval(8, 8, 7, 7, OAKEN); for (let y = 0; y < 18; y++) for (let x = 0; x < 18; x++) if (Math.hypot(x - 8, y - 8) < 5) g.set(x, y, null); g.line(8, 2, 8, 14, 1, OAKEN).line(2, 8, 14, 8, 1, OAKEN); g.rect(2, 15, 15, 2, WOOD); return g; }, "woven rug seen from above": () => { const g = new Pix(30, 20); g.rect(0, 0, 30, 20, "#b34a3a").rect(2, 2, 26, 16, "#e0b85a").rect(3, 3, 24, 14, "#8c3f4a"); for (let x = 6; x < 26; x += 6) for (let k = 0; k < 4; k++) g.rect(x - k + 1, 6 + k, k * 2 + 1, 1, "#e0b85a").rect(x - k + 1, 13 - k, k * 2 + 1, 1, "#e0b85a"); return g; },
  "standing lantern": () => { const g = new Pix(8, 20); g.rect(3, 7, 2, 12, WOOD).rect(1, 18, 6, 2, WOOD); g.box(1, 0, 6, 8, "#4a4a58"); g.rect(2, 2, 4, 4, "#ffd95e"); return g; }, anvil: () => { const g = new Pix(16, 14); g.box(4, 9, 8, 5, WOOD); g.box(0, 1, 16, 4, "#8f95a6"); g.box(4, 5, 8, 4, "#6f7486"); return g; },
  "smith's forge hearth": f => { const g = new Pix(32, 34); masonry(g, 0, 10, 32, 24, "#86808c"); masonry(g, 9, 0, 14, 10, "#86808c"); g.box(0, 9, 32, 4, "#a8a4b0"); g.rect(5, 15, 22, 10, "#33222a"); g.rect(6, 22, 20, 3, "#d8473a"); for (let x = 7; x < 25; x += 3) g.rect(x, 21 + (x + f) % 2, 2, 2, "#ffb43a"); flame(g, 16, 14, f, .65); return g; }, "workbench with tools": () => { const g = table(32, 22); g.rect(5, 3, 7, 2, "#b9c4d0").rect(12, 3, 4, 2, WOOD).rect(20, 2, 2, 7, WOOD).rect(18, 2, 6, 3, "#8f95a6"); return g; },
  "weapon rack": () => { const g = new Pix(20, 24); g.box(0, 6, 20, 3, WOOD).box(0, 18, 20, 3, WOOD); g.rect(1, 6, 2, 18, WOOD).rect(17, 6, 2, 18, WOOD); for (const x of [5, 10, 14]) { g.line(x, 1, x, 14, 2, "#c8d2dc"); g.rect(x - 1, 14, 4, 1, "#f2c14e").rect(x, 15, 2, 4, "#6b4226"); } return g; }, loom: () => { const g = new Pix(28, 28); g.box(0, 0, 3, 28, OAKEN).box(25, 0, 3, 28, OAKEN).box(0, 2, 28, 3, OAKEN).box(0, 22, 28, 3, OAKEN); for (let x = 4; x < 24; x++) g.rect(x, 5, 1, 17, x % 4 < 2 ? "#e9dcc0" : "#c4574a"); return g; },
  "bread oven": f => { const g = new Pix(28, 28); g.oval(14, 14, 14, 14, "#c08a6a"); g.rect(0, 14, 28, 14, "#c08a6a").rect(0, 27, 28, 1, "#8a5a48"); g.oval(14, 19, 7, 7, "#33222a"); flame(g, 14, 15, f, .55); return g; }, cauldron: () => { const g = new Pix(16, 15); g.oval(7.5, 8, 7.5, 6.5, "#4a4a58"); g.oval(7.5, 4, 6, 2, "#6fc04a"); g.rect(2, 13, 2, 2, "#33333f").rect(11, 13, 2, 2, "#33333f"); return g; },
  bookshelf: () => { const g = new Pix(22, 30); g.box(0, 0, 22, 30, OAKEN); for (const y of [3, 12, 21]) { g.rect(2, y, 18, 7, "#4a2f2a"); for (let x = 2; x < 19; x += 3) g.rect(x, y + 1 + x % 2, 2, 6 - x % 2, ["#c4574a", "#5a86b0", "#7fa04a", "#e0a83a"][(x + y) % 4]); } return g; }, "shop counter": () => { const g = table(38, 22); jars(g, 4, 3, 7); return g; }, "large carved chair": () => { const g = new Pix(16, 28); g.box(1, 0, 14, 18, OAKEN); g.rect(4, 4, 8, 10, "#b34a3a"); g.box(0, 16, 16, 5, OAKEN); g.rect(1, 21, 3, 7, WOOD).rect(12, 21, 3, 7, WOOD); return g; },
  "stone altar": () => { const g = new Pix(32, 20); g.box(0, 0, 32, 6, mix(STONE, .12)); masonry(g, 3, 6, 26, 14); return g; }, millstone: () => { const g = new Pix(26, 16); g.oval(12.5, 10, 12.5, 6, STONE); g.oval(12.5, 6, 9, 5, mix(STONE, .1)); g.oval(12.5, 6, 2, 1.4, "#4a4658"); return g; }, "alchemy table": () => { const g = table(30, 22); g.rect(5, 1, 4, 5, "#6ff0e0").rect(12, 2, 3, 4, "#c4574a").rect(20, 1, 5, 5, "#8a6ac0"); return g; }, "writing desk": () => { const g = table(24, 20); g.rect(4, 3, 8, 5, "#f4ead2").line(15, 7, 18, 1, 1, "#ffffff"); return g; },
  "tanning rack": () => { const g = new Pix(28, 26); g.line(2, 0, 2, 25, 2, WOOD).line(24, 0, 24, 25, 2, WOOD).box(0, 1, 28, 2, WOOD); g.box(6, 4, 16, 17, "#c08a5a"); return g; },
  campfire: f => { const g = new Pix(20, 21); flame(g, 10, 1, f); for (const [x, y] of [[1, 16], [5, 18], [10, 18], [14, 17], [16, 14], [1, 13]]) g.box(x, y, 4, 3, STONE); g.rect(5, 14, 11, 1, "#6b3d28").rect(4, 15, 12, 2, OAKEN); return g; },
  "stone well": () => { const g = new Pix(28, 32); for (let y = 0; y < 32; y++) for (let x = 0; x < 28; x++) { const d = Math.hypot((x - 13.5) / 13, (y - 19) / 6); if (y < 9 && x > 6 - y && x < 21 + y) g.set(x, y, y > 6 ? "#8a3a34" : (x + y) % 5 ? "#c4574a" : "#a84640"); else if ((x === 5 || x === 6 || x === 21 || x === 22) && y < 19) g.set(x, y, "#7a4a30"); else if (d < 1) g.set(x, y, d < .68 ? y < 18 ? "#2a3a5a" : "#4a8ac0" : "#b4b4c0"); else if (y >= 19 && Math.hypot((x - 13.5) / 13, (y - 25) / 6) < 1) g.set(x, y, y === 27 || (x + (y > 27 ? 3 : 0)) % 7 === 0 ? "#5b5a6c" : x < 9 ? "#a4a4b2" : "#868694"); } return g; },
  "market stall": () => { const g = new Pix(46, 42); for (let y = 0; y < 16; y++) for (let x = 0; x < 46; x++) { const c = Math.floor(x / 6) % 2 ? "#f4ead2" : "#3f78b8"; if (y < 13 || x % 6 > 0 && x % 6 < 5) g.set(x, y, y < 2 ? mix(c, .3) : y > 10 ? mix(c, -.22) : c); } g.rect(2, 16, 2, 26, WOOD).rect(42, 16, 2, 26, WOOD); planksOn(g, 4, 28, 38, 12, OAKEN, true); g.box(3, 25, 40, 4, "#c98d52"); for (const [x, c] of [[6, "#d8473a"], [18, "#f0a23a"], [30, "#8cc04a"]]) for (const [i, j] of [[0, 2], [4, 2], [7, 2], [2, 0], [5, 0]]) g.oval(x + i, 21 + j, 1.6, 1.6, c); return g; },
};
const LEAF = { oak: ["#4a9a42", "#2f8a55", "#5aa043"], birch: ["#7fb04a", "#6fa850", "#8ab850"], pine: ["#2f7a5a", "#2f6f4a", "#3a7f55"] };
const NATURE = {
  oak: v => oak(LEAF.oak[v % 3], v), "oak autumn": v => oak(["#e0913a", "#d0622f", "#d9a83a"][v % 3], v), "oak snow": v => bare(v, true), birch: v => birch(LEAF.birch[v % 3], v), "birch autumn": v => birch(["#e8c04a", "#f0cf5a", "#d9a83a"][v % 3], v), pine: v => pine(LEAF.pine[v % 3], v), "pine snow": v => pine(LEAF.pine[v % 3], v, true), "dead tree": v => bare(v), "dead tree snow": v => bare(v, true),
  "tree stump": () => { const g = new Pix(16, 13); trunk(g, 2, 5, 12, 8); g.oval(7.5, 4.5, 6.5, 3.6, "#d9a86a"); g.oval(7.5, 4.5, 3.4, 1.8, "#b98a50"); g.set(7, 4, "#8a5a34"); return g; }, "leafy bush": v => leaves(new Pix(22, 17, 6 + v), [[7, 10, 6], [15, 10, 6], [11, 7, 6], [11, 11, 5]], ["#4a9a42", "#2f8a55", "#6aa03a"][v % 3]), "leafy bush snow": v => snowOn(NATURE["leafy bush"](v)),
  reeds: v => { const g = new Pix(20, 22, 72 + v); for (let i = 0; i < 9; i++) { const x = 1 + i * 2.1, h = 9 + g.rnd() * 10, k = (g.rnd() - .5) * 4; g.line(x, 21, x + k, 21 - h, 1, i % 2 ? "#6fa04a" : "#4f8a44"); if (i % 3 === 0) g.rect(x + k, 21 - h - 1, 2, 5, "#8a5230"); } return g; }, mushrooms: v => { const g = new Pix(22, 14); shroom(g, 10, 1, v % 2 ? "#c98a4a" : "#c4453c"); shroom(g, 0, 3, v % 2 ? "#b0703a" : "#d8634a"); return g; },
  boulder: v => moss(rock(22 + v % 3 * 2, 17, "#9896a4", v), 3), "rocky outcrop": () => { const g = new Pix(56, 38, 73); for (const [x, y, w, h] of [[14, 24, 14, 13], [42, 26, 14, 11], [28, 18, 16, 18], [24, 31, 14, 7]]) g.oval(x, y, w, h, "#8f8c9b"); g.rect(0, 37, 56, 1, null); g.line(28, 8, 32, 20, 1, "#5b5a6c").line(14, 16, 11, 26, 1, "#5b5a6c").line(44, 20, 48, 30, 1, "#5b5a6c"); return moss(g, 12); },
  "iron ore": () => ore("#c4683a"), "copper ore": () => ore("#3fb09a"), "glowing crystal": () => { const g = new Pix(26, 32); for (const [cx, b, w, h] of [[6, 30, 4, 14], [19, 30, 4, 17], [12, 31, 6, 27]]) for (let y = 0; y < h; y++) for (let x = -w; x <= w; x++) if (Math.abs(x) <= (y < w ? y * .9 : w - .5)) g.set(cx + x, b - h + y, x < -w / 3 ? "#e8fffb" : x < w / 4 ? "#7deaf0" : "#3aa4d8"); return spark(g, [[3, 5], [22, 4]]); },
  "fallen log": () => { const g = new Pix(38, 13, 74); for (let y = 0; y < 11; y++) for (let x = 3; x < 38; x++) g.set(x, y + 1, y < 2 ? mix(WOOD, .3) : y > 8 ? mix(WOOD, -.35) : (x + y * 3) % 9 === 0 ? mix(WOOD, -.2) : WOOD); g.oval(4, 6, 4, 5.4, "#d9a86a"); g.oval(4, 6, 2, 3, "#b98a50"); return moss(g, 6); },
};
const FRAMES = new Set(["campfire", "stone hearth with a fire", "smith's forge hearth", "bread oven"]), FLAT = /rug|mosaic|paved|stairway/;
const made = new Map();
// Any thing that isn't a person. v picks one of a few shapes, f is the moment for flames and legs. Null when there is no drawing.
export function thing(name, v = 0, f = 0) {
  const crop = name.match(/^(.*) ([1-4])$/), big = name === "giant", beastly = BEAST[name] || name === "chicken", fire = FRAMES.has(name); v = NATURE[name] ? v % 3 : 0; f = big ? f % 7 : beastly ? f % 4 : fire ? f % 3 : 0;
  const key = `${name}|${v}|${f}`; let c = made.get(key); if (c !== undefined) return c;
  const g = NATURE[name] ? NATURE[name](v) : crop && CROP[crop[1]] ? CROP[crop[1]](+crop[2]) : BEAST[name] ? beast(BEAST[name], f) : name === "chicken" ? chicken(f) : big ? giant(f) : RUINS[name] ? RUINS[name]() : THINGS[name] ? THINGS[name](f) : null;
  c = g && { c: g.bake(!crop || crop[1] === "berry bush"), ax: g.w / 2 + 1, ay: FLAT.test(name) ? g.h + 1 : g.h + 1, tall: g.h, wide: g.w }; made.set(key, c); return c;
}
// How broad the shadow under it is, in pixels. 0 for none.
export const shadowOf = n => /^(oak|birch|dead tree)/.test(n) ? 13 : /^pine/.test(n) ? 11 : /^(leafy|berry) bush [^1]|^leafy bush/.test(n) ? 10 : n === "boulder" || / ore$/.test(n) ? 12 : n === "rocky outcrop" ? 27 : n === "deer" || n === "wolf" || n === "bear" ? 11 : n === "sheep" || n === "dog" ? 8 : n === "chicken" || n === "rabbit" ? 4 : n === "stone well" ? 14 : 0;

// ---- walls, floors and roofs ---------------------------------------------------------------------------------
export const WALL_PX = 28, WALL = WALL_PX / 16;
const blocks = new Map(), BASE = { timber: "#9a6238", wattle: "#ead3a4", stone: "#9a9aa8", planks: "#b57a48", "straw earth": "#b98f58", "packed earth": "#a87c50", flagstone: "#a09eac", thatch: "#d9a84e", shingle: "#a8583c", "cut stone": "#aeb0bc", brick: "#b5593f", plaster: "#eadfc6", "polished planks": "#c98a50", cobbles: "#8f8b96", "clay tiles": "#c07048", "patterned tiles": "#d8c49a" };
export function block(mat, part, v = 0) { // part: face (1 x 1.75 tiles, seen from the front), top or floor
  const key = mat + part + v; let c = blocks.get(key); if (c) return c; const h = part === "face" ? WALL_PX : 16, g = new Pix(16, h, 81 + v), b = BASE[mat] || BASE.timber;
  if (part === "top") { const t = mat === "wattle" ? "#8a5a3c" : b; g.rect(0, 0, 16, 16, mix(t, -.24)); for (let x = 0; x < 16; x += 5) g.rect(x, 0, 1, 16, mix(t, -.36)); g.rect(0, 0, 16, 1, mix(t, .1)); }
  else if (part === "face") {
    if (mat === "timber") for (let y = 0; y < h; y++) for (let x = 0; x < 16; x++) { const r = y % 7; g.set(x, y, r === 6 ? mix(b, -.5) : r === 0 ? mix(b, .3) : r > 3 ? mix(b, -.2) : (x * 3 + y * 5 + v * 7) % 23 === 0 ? mix(b, -.22) : b); }
    else if (mat === "brick" || mat === "cut stone") { const n = mat === "brick" ? 4 : 9, l = mat === "brick" ? 8 : 16; for (let y = 0; y < h; y++) for (let x = 0; x < 16; x++) { const r = Math.floor(y / n), u = x + (r % 2) * l / 2; g.set(x, y, y % n === n - 1 || u % l === l - 1 ? mix(b, mat === "brick" ? .35 : -.35) : y % n === 0 ? mix(b, .2) : hash(r + v * 5, u / l | 0) > .7 ? mix(b, -.12) : b); } }
    else if (mat === "plaster") { g.rect(0, 0, 16, h, b).rect(0, 0, 16, 2, mix(b, -.2)).rect(0, h - 4, 16, 4, mix(b, -.25)).rect(0, h - 4, 16, 1, mix(b, -.4)); for (let i = 0; i < 3; i++) g.rect(g.rnd() * 12, 4 + g.rnd() * (h - 10), 3, 1, mix(b, -.1)); }
    else if (mat === "stone") { for (let y = 0; y < h; y++) for (let x = 0; x < 16; x++) { const r = Math.floor(y / 7), u = x + (r % 2) * 4; g.set(x, y, y % 7 === 6 || u % 8 === 7 ? mix(b, -.45) : y % 7 === 0 ? mix(b, .3) : hash(r + v * 5, u >> 3) > .7 ? mix(b, -.14) : b); } }
    else { g.rect(0, 0, 16, h, b).rect(0, 4, 16, 3, mix(b, -.14)); g.rect(0, 0, 16, 4, "#7a4a30").rect(0, 0, 16, 1, "#a8693c").rect(0, 3, 16, 1, "#5e3628"); for (let x = 0; x < 16; x++) for (let y = h - 6; y < h; y++) g.set(x, y, y === h - 3 || (x + (y > h - 3 ? 4 : 0)) % 8 === 0 ? "#5b5a6c" : "#9a9aa8"); if (v % 3 === 0) g.rect(0, 0, 3, h - 6, "#7a4a30").rect(2, 1, 1, h - 7, "#5e3628"); }
  } else if (mat === "planks" || mat === "polished planks") { for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) g.set(x, y, y % 5 === 4 ? mix(b, -.3) : (x + (y / 5 | 0) * 6 + v * 3) % 16 === 0 ? mix(b, -.3) : y % 5 === 0 ? mix(b, .1) : b); }
  else if (/tiles$/.test(mat)) { for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) { const u = x % 8, w = y % 8, d = Math.abs(u - 3) + Math.abs(w - 3); g.set(x, y, u === 7 || w === 7 ? mix(b, -.28) : mat === "patterned tiles" && (d === 3 || d === 0) ? "#4f7fa8" : (x >> 3) + (y >> 3) & 1 ? mix(b, .1) : b); } }
  else if (mat === "cobbles") { for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) { const r = y >> 2, u = x + (r % 2) * 2 + 16, d = u % 4 === 3 || y % 4 === 3; g.set(x, y, d ? mix(b, -.3) : u % 4 === 0 && y % 4 === 0 ? mix(b, .2) : hash(r + v * 3, u >> 2) > .6 ? mix(b, -.1) : b); } }
  else if (mat === "flagstone") { for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) { const r = y >> 3, u = x + r * 4; g.set(x, y, y % 8 === 7 || u % 8 === 7 ? mix(b, -.26) : hash(r + v, u >> 3) > .7 ? mix(b, .12) : b); } }
  else { g.rect(0, 0, 16, 16, b); for (let i = 0; i < (mat === "straw earth" ? 7 : 3); i++) g.rect(g.rnd() * 13, g.rnd() * 15, 3, 1, mat === "straw earth" ? i % 2 ? "#e6c678" : "#96703f" : mix(b, -.14)); }
  c = bakeFlat(g); blocks.set(key, c); return c;
}
const bakeFlat = g => { const c = new OffscreenCanvas(g.w, g.h), q = c.getContext("2d"), im = q.createImageData(g.w, g.h); g.p.forEach((v, i) => { if (v) { const [r, a, b] = rgb(v); im.data.set([r, a, b, 255], i * 4); } }); q.putImageData(im, 0, 0); return c; };
export function doorPic() { return doorPic.c ||= (() => { const g = new Pix(16, WALL_PX); g.rect(0, 0, 16, WALL_PX, "#4a2a26").rect(1, 3, 14, WALL_PX - 3, "#5e3628"); planksOn(g, 2, 5, 12, WALL_PX - 5, OAKEN, true); g.rect(2, 9, 12, 2, "#55586a").rect(2, 20, 12, 2, "#55586a").rect(11, 15, 2, 2, "#f2c14e"); return bakeFlat(g); })(); }
export function windowPic(snow) { return windowPic.c ||= (() => { const g = new Pix(12, 12); g.rect(0, 0, 12, 12, "#5e3628"); for (let y = 1; y < 11; y++) for (let x = 1; x < 11; x++) if (x !== 5 && x !== 6 && y !== 5) g.set(x, y, (x + y) % 7 < 2 ? "#fff3b8" : "#f6cf62"); return bakeFlat(g); })(); }
// A whole roof as one picture. has(i, r) says which tiles are on already, edge(r) where row r ends up, in tiles from the top.
export function roofPic(mat, w, d, has, edge, H, snow) {
  const W = (w + 1) * 16, g = new Pix(W, Math.ceil(H * 16)), R = snow ? "#eef4fa" : BASE[mat] || BASE.thatch, mid = d / 2, ridge = Math.round(edge(mid) * 16), top = Math.round(edge(0) * 16), low = Math.round(edge(d) * 16) + 6, pic = (x, y) => {
    const back = y < ridge, u = back ? ridge - y : y - ridge, s = mat === "shingle" ? 5 : 6, n = mat === "shingle" ? 6 : 7, sh = Math.floor(x / s) % 2 * (mat === "shingle" ? 3 : 2), row = Math.floor((u + sh) / n), e = (u + sh) % n; let k = u < 3 ? .4 : u === 3 ? -.3 : e === n - 1 ? -.34 : e === n - 2 && x % 3 ? -.16 : e === 0 ? .24 : (x * 5 + row * 11) % 13 === 0 ? -.16 : mat === "shingle" && x % s === 0 ? -.22 : 0; if (snow) k *= u < 3 ? 1 : .45; if (back && u > 2) k -= .18; if (y > low - 4) k = -.42; return k ? mix(R, k) : R; };
  for (let x = 1; x < W - 1; x++) { const i = Math.max(0, Math.min(w - 1, Math.floor((x - 8) / 16))); for (let r = 0; r < d; r++) { if (!has(i, r)) continue; let a = Math.round(edge(r) * 16), b = Math.round(edge(r + 1) * 16); if (a > b) [a, b] = [b, a]; if (r === d - 1) b += 6; for (let y = Math.max(top, a); y < b; y++) { if (y - top < 4 && (x < 5 - (y - top) || x > W - 6 + (y - top))) continue; g.set(x, y, pic(x, y)); } } }
  return g.bake();
}

// ---- the ground: flat colours, soft patches, and a tuft here and there -------------------------------------------
export const GRASS = ["#83b34a", "#93b043", "#b7993f", "#a5a883", "#e6eef5"];
const LAND = { 0: "#2f6fa8", 1: "#4a96c4", 2: "#e6cf8e", 4: "#639a48", 5: "#6f9450", 6: "#9896a4", 7: "#b98a55", 8: "#d5a868", 9: "#9a6a42" }, COLD = { 4: "#8f9a78", 5: "#8a9880" };
const noise = (x, y, s) => { const a = Math.floor(x / s), b = Math.floor(y / s), f = x / s - a, g = y / s - b, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g), l = (p, q, k) => p + (q - p) * k; return l(l(hash(a, b), hash(a + 1, b), u), l(hash(a, b + 1), hash(a + 1, b + 1), u), v); };
const STAMP = { tuft: ["l...l", "l.l.l", "l.l.l", "..l.."], blade: ["l..", "l.l", "l.l"], leaf: [".l.", "lll"], twig: ["d...", ".ddd"], stone: [".ll.", "llld", ".dd."], pebble: ["lll", "ddd"], wave: [".www.", "w...w"], flower: [".f.", "fyf", ".f.", ".g."], bits: ["l..", "..d"], drift: ["..dddd", "dd...."] };
export const WET = k => k < 2;
export function groundPic(terrain, w, h, cx, cy, look, SQ = 16) {
  const N = SQ * 16, X0 = cx * N, Y0 = cy * N, c = new OffscreenCanvas(N, N), g = c.getContext("2d"), im = g.createImageData(N, N), d = im.data, M = N + 4, kind = new Uint8Array(M * M);
  const T = (x, y) => { const k = terrain[Math.max(0, Math.min(h - 1, y))].charCodeAt(Math.max(0, Math.min(w - 1, x))) - 65; return k === 10 ? 1 : k; };
  for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) { const x = X0 + i - 2, y = Y0 + j - 2; let k = T(x >> 4, y >> 4); if (k !== 9) { const q = T((x + (noise(x, y, 7) - .5) * 20) >> 4, (y + (noise(x + 900, y, 7) - .5) * 20) >> 4); if (q !== 9) k = q; } kind[j * M + i] = k; }
  const put = (x, y, col) => { if (x < 0 || y < 0 || x >= N || y >= N) return; const q = rgb(col), i = (y * N + x) * 4; d[i] = q[0]; d[i + 1] = q[1]; d[i + 2] = q[2]; d[i + 3] = 255; }, colour = k => look === 4 && k > 2 && k < 9 ? k === 6 ? "#c4cbd8" : k === 8 ? "#d3d8dc" : GRASS[4] : k === 3 ? GRASS[look] : look === 3 && COLD[k] || LAND[k];
  const green = k => k > 2 && k < 6;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const at = (a, b) => kind[(y + 2 + b) * M + x + 2 + a], k = at(0, 0), b = colour(k), wx = X0 + x, wy = Y0 + y; let q = b;
    if (k === 9) q = wy % 5 === 4 ? mix(b, -.32) : wy % 5 === 0 ? mix(b, .16) : b;
    else { const n = noise(wx, wy * 1.6, 34); q = n > .68 ? mix(b, k < 2 ? .1 : .12) : n < .27 ? mix(b, -.1) : b; }
    if (k < 2) { if (!WET(at(0, -1)) || !WET(at(0, -2))) q = mix(b, -.34); else if (!WET(at(0, 1)) || !WET(at(-1, 0)) || !WET(at(1, 0))) q = "#d6eef4"; } // a dark bank above, foam along the other sides
    else if (k !== 9 && !green(k) && green(at(0, -1)) || k > 5 && k !== 9 && (green(at(-1, 0)) || green(at(1, 0)) || green(at(0, 1)))) q = mix(b, look === 4 ? -.1 : -.24);
    put(x, y, q);
  }
  for (let j = 0; j < N; j += 12) for (let i = 0; i < N; i += 12) {
    const wx = X0 + i, wy = Y0 + j, r = hash(wx, wy + 5), x = i + Math.floor(hash(wx + 3, wy) * 6), y = j + 2 + Math.floor(hash(wx, wy + 9) * 5), k = kind[(y + 2) * M + x + 2]; if (r > .42 || kind[(Math.min(N, y + 4) + 2) * M + Math.min(N, x + 5) + 2] !== k) continue; const b = colour(k); let s = null, bloom = null;
    if (look === 4 && k > 2 && k < 9) s = r < .1 ? "drift" : null; else if (k === 3) s = look < 2 && r < .035 ? "flower" : r < .2 ? "tuft" : "blade"; else if (k === 4) s = r < .12 ? "twig" : r < .3 ? "leaf" : "blade"; else if (k === 5) s = r < .2 ? "tuft" : "blade"; else if (k < 2) s = r < .22 ? "wave" : null; else if (k === 9) s = null; else if (k === 2) s = r < .14 ? "pebble" : r < .22 ? "bits" : null; else s = r < .1 ? "stone" : r < .24 ? "pebble" : null;
    if (!s) continue; if (s === "flower") bloom = ["#ffffff", "#ffd95e", "#f08a9a", "#a9b8ff"][Math.floor(hash(wx + 1, wy + 1) * 4)]; const dark = r * 100 % 2 < 1.1, cs = { l: s === "leaf" ? mix("#c98a3a", dark ? -.15 : .1) : mix(b, s === "stone" || s === "pebble" ? .3 : dark ? -.26 : .3), d: mix(b, -.28), w: mix(b, .45), f: bloom, y: "#f2a93a", g: mix(b, -.3) };
    STAMP[s].forEach((row, v) => [...row].forEach((ch, u) => { if (ch !== ".") put(x + u, y + v, cs[ch]); }));
  }
  g.putImageData(im, 0, 0); return c;
}
