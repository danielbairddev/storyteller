// The list of everything the viewer can draw.
import { thing, figure, looksOf } from "/viewer/pixel.js";
const PEOPLE_A = ["child", "woman farmer", "man farmer", "elder"], PEOPLE_B = ["smith", "hunter", "trader", "fighter"];
const RACES = ["human", "elf", "dwarf", "orc"], VIEWS = ["front", "side", "back", "work"];
const people = (r, rows) => rows.flatMap(p => VIEWS.map(v => `${r} ${p} ${v}`));
const four = (...plants) => plants.flatMap(p => [0, 1, 2, 3].map(i => `${p} ${i + 1}`));
export const SHEETS = {
  1: ["Humans A", people("human", PEOPLE_A)], 2: ["Humans B", people("human", PEOPLE_B)],
  3: ["Elves A", people("elf", PEOPLE_A)], 4: ["Elves B", people("elf", PEOPLE_B)],
  5: ["Dwarves A", people("dwarf", PEOPLE_A)], 6: ["Dwarves B", people("dwarf", PEOPLE_B)],
  7: ["Orcs A", people("orc", PEOPLE_A)], 8: ["Orcs B", people("orc", PEOPLE_B)],
  9: ["Early buildings", ["hide tent", "open lean-to", "round thatched hut", "long thatched hut", "timber cottage", "stone cottage", "farmhouse", "barn", "raised grain store", "stone well", "campfire", "market stall", "animal pen", "wooden fence", "wooden footbridge", "small wayside shrine"]],
  10: ["Later buildings", ["forge", "watermill", "bakery", "tannery", "weaver's workshop", "mine entrance", "sawmill", "dock", "inn", "great hall", "watchtower", "palisade", "stone wall", "stone gatehouse", "library", "wizard's workshop"]],
  11: ["Ruins", ["broken tower", "fallen arch", "standing stones", "cracked statue", "overgrown temple", "sealed vault", "dry fountain", "shattered dome", "stone tablet", "broken columns", "glowing relic", "buried door", "ruined wall", "ancient machine", "old altar", "fallen soldier"]],
  12: ["Crops", four("wheat", "cabbages", "roots", "berry bush")],
  13: ["Nature", ["oak", "pine", "birch", "dead tree", "oak autumn", "oak snow", "tree stump", "leafy bush", "reeds", "mushrooms", "boulder", "rocky outcrop", "iron ore", "copper ore", "glowing crystal", "fallen log"]],
  14: ["Animals", ["cow", "sheep", "pig", "chicken", "horse", "ox cart", "dog", "deer", "rabbit", "boar", "wolf", "bear", "giant spider", "griffin", "troll", "dragon"]],
  15: ["Ground", ["spring grass", "summer grass", "autumn grass", "snow", "bare earth", "ploughed field", "mud", "sand", "forest floor", "marsh", "gravel", "rock", "shallow water", "deep water", "ice", "dirt road"]],
  16: ["Home furniture", ["single bed", "double bed", "straw sleeping mat", "baby's cradle", "dining table", "bench", "stool", "wooden chest", "shelf with jars", "stone hearth with a fire", "cooking pot", "barrel", "grain sacks", "spinning wheel", "woven rug seen from above", "standing lantern"]],
  17: ["Workshop furniture", ["anvil", "smith's forge hearth", "workbench with tools", "loom", "bread oven", "shop counter", "weapon rack", "tanning rack", "millstone", "bookshelf", "writing desk", "cauldron", "alchemy table", "stone altar", "feasting table", "large carved chair"]],
  18: ["Floors and walls", ["packed earth", "straw earth", "planks", "polished planks", "flagstone", "cobbles", "clay tiles", "patterned tiles", "wattle", "plaster and beams", "log wall", "timber", "stone", "cut stone", "brick", "plaster"]],
};
export const TEXTURES = new Set([15, 18]);

// True sizes in metres, which are also map tiles. h = height, w = width.
export const SIZE = {
  "human adult": { h: 1.75 }, "elf adult": { h: 1.9 }, "dwarf adult": { h: 1.35 }, "orc adult": { h: 2.05 },
  "hide tent": { w: 3.5 }, "open lean-to": { w: 4 }, "round thatched hut": { w: 6 }, "long thatched hut": { w: 11 }, "timber cottage": { w: 8 }, "stone cottage": { w: 8 }, "farmhouse": { w: 10 }, "barn": { w: 10 }, "raised grain store": { w: 5 },
  "stone well": { w: 2 }, "campfire": { w: 1.7 }, "market stall": { w: 3 }, "animal pen": { w: 7 }, "wooden fence": { w: 2.5 }, "wooden footbridge": { w: 5 }, "small wayside shrine": { w: 1.6 },
  "forge": { w: 8 }, "watermill": { w: 9 }, "bakery": { w: 8 }, "tannery": { w: 8 }, "weaver's workshop": { w: 8 }, "mine entrance": { w: 5 }, "sawmill": { w: 10 }, "dock": { w: 8 }, "inn": { w: 12 }, "great hall": { w: 18 }, "watchtower": { w: 4 }, "palisade": { w: 4 }, "stone wall": { w: 4 }, "stone gatehouse": { w: 9 }, "library": { w: 13 }, "wizard's workshop": { w: 9 },
  "broken tower": { w: 5 }, "broken columns": { w: 3.5 }, "ancient machine": { w: 4 }, "old altar": { w: 2.4 }, "fallen soldier": { w: 2 }, "fallen arch": { w: 5 }, "cracked statue": { h: 3.6 }, "overgrown temple": { w: 9 }, "sunken stairway": { w: 3.5 }, "buried door": { w: 3 }, "collapsed bridge": { w: 7 }, "standing stones": { w: 4.5 }, "old paved road": { w: 3 }, "shattered dome": { w: 7 }, "stone tablet": { h: 1.6 }, "glowing relic": { h: 1.3 }, "sealed vault": { w: 4 }, "dry fountain": { w: 3 }, "ruined wall": { w: 4 }, "mosaic floor": { w: 3.5 },
  "wheat": { w: 1.25 }, "cabbages": { w: 1.1 }, "roots": { w: 1.1 }, "berry bush": { w: 1.4 },
  "oak": { h: 7 }, "pine": { h: 8 }, "birch": { h: 7 }, "dead tree": { h: 5 }, "oak autumn": { h: 7 }, "oak snow": { h: 7 }, "tree stump": { w: 1 }, "leafy bush": { w: 1.5 }, "reeds": { h: 1.4 }, "mushrooms": { w: .6 }, "boulder": { w: 1.4 }, "rocky outcrop": { w: 3.4 }, "iron ore": { w: 1.6 }, "copper ore": { w: 1.6 }, "glowing crystal": { h: 1.6 }, "fallen log": { w: 2.4 },
  "cow": { w: 2.3 }, "sheep": { w: 1.25 }, "pig": { w: 1.3 }, "chicken": { h: .45 }, "horse": { w: 2.4 }, "ox cart": { w: 5 }, "dog": { w: .95 }, "deer": { h: 1.5 }, "rabbit": { h: .4 }, "boar": { w: 1.4 }, "wolf": { w: 1.5 }, "bear": { w: 2.1 }, "giant spider": { w: 2.5 }, "griffin": { w: 3.6 }, "troll": { h: 3.2 }, "dragon": { w: 10 },
  "single bed": { w: 1 }, "double bed": { w: 1.9 }, "straw sleeping mat": { w: 1 }, "baby's cradle": { w: .85 }, "dining table": { w: 1.9 }, "bench": { w: 1.7 }, "stool": { h: .5 }, "wooden chest": { w: .95 }, "shelf with jars": { w: 1 }, "stone hearth with a fire": { w: 1.9 }, "cooking pot": { w: .9 }, "barrel": { h: 1 }, "grain sacks": { w: 1 }, "spinning wheel": { w: 1.1 }, "woven rug seen from above": { w: 1.9 }, "standing lantern": { h: 1.3 },
  "anvil": { w: 1 }, "smith's forge hearth": { w: 2 }, "workbench with tools": { w: 2 }, "loom": { w: 1.8 }, "bread oven": { w: 1.8 }, "shop counter": { w: 2.4 }, "weapon rack": { w: 1.3 }, "tanning rack": { w: 1.8 }, "millstone": { w: 1.6 }, "bookshelf": { w: 1.4 }, "writing desk": { w: 1.5 }, "cauldron": { w: 1 }, "alchemy table": { w: 1.9 }, "stone altar": { w: 2 }, "feasting table": { w: 4.5 }, "large carved chair": { h: 1.8 },
};
export function sizeOf(name) {
  const race = RACES.find(r => name.startsWith(r + " "));
  if (race) return { h: SIZE[race + " adult"].h, person: true, child: name.includes(" child ") };
  return SIZE[name] || SIZE[name.replace(/ [1-4]$/, "")] || { w: 1 };
}

// ---- small pixel painter for the stand-ins, at 16 pixels to a tile -------------------------
const INK = "#2b1d1a";
class Pix {
  constructor(w, h, seed = 1) { this.w = w = Math.ceil(w); this.h = h = Math.ceil(h); this.c = new OffscreenCanvas(w, h); this.g = this.c.getContext("2d", { willReadFrequently: true }); this.s = seed; }
  rnd() { this.s = (this.s * 16807 + 11) % 2147483647; return this.s / 2147483647; }
  r(x, y, w, h, c) { this.g.fillStyle = c; this.g.fillRect(Math.round(x), Math.round(y), Math.max(1, Math.round(w)), Math.max(1, Math.round(h))); return this; }
  o(cx, cy, rx, ry, c) { this.g.fillStyle = c; for (let y = Math.ceil(cy - ry); y <= cy + ry; y++) { const k = rx * Math.sqrt(Math.max(0, 1 - ((y - cy) / ry) ** 2)); this.g.fillRect(Math.round(cx - k), y, Math.max(1, Math.round(2 * k)), 1); } return this; }
  tri(x, y, w, h, c) { this.g.fillStyle = c; for (let i = 0; i < h; i++) { const k = w * (i + 1) / h; this.g.fillRect(Math.round(x + (w - k) / 2), y + i, Math.max(1, Math.round(k)), 1); } return this; }
  blobs(cx, cy, rx, ry, cols, n) { this.o(cx, cy, rx, ry, cols[0]); for (let i = 0; i < n; i++) { const a = this.rnd() * 6.28, k = Math.sqrt(this.rnd()), x = cx + Math.cos(a) * rx * k * .85, y = cy + Math.sin(a) * ry * k * .85, q = (x - cx) / rx + (y - cy) / ry; this.o(x, y, 1.5 + this.rnd() * 2, 1 + this.rnd() * 1.5, cols[q < -.25 ? 2 : q > .4 ? 0 : 1]); } return this; }
  done() { // dark outline around the shape
    const { w, h, g } = this, src = g.getImageData(0, 0, w, h), out = new OffscreenCanvas(w + 2, h + 2), og = out.getContext("2d"), d = src.data, a = (x, y) => x >= 0 && y >= 0 && x < w && y < h && d[(y * w + x) * 4 + 3] > 40;
    og.fillStyle = INK;
    for (let y = -1; y <= h; y++) for (let x = -1; x <= w; x++) if (!a(x, y) && (a(x - 1, y) || a(x + 1, y) || a(x, y - 1) || a(x, y + 1))) og.fillRect(x + 1, y + 1, 1, 1);
    og.drawImage(this.c, 1, 1); return out;
  }
}
const pick = (o, k) => o[k];
function drawPerson(name) {
  const race = RACES.find(r => name.startsWith(r + " ")), view = name.split(" ").pop(), who = name.slice(race.length + 1, -view.length - 1);
  const child = who === "child", H = Math.round(sizeOf(name).h * 16 * (child ? .66 : 1)), broad = pick({ human: 9, elf: 8, dwarf: 11, orc: 12 }, race) * (child ? .8 : 1);
  const skin = pick({ human: { "woman farmer": "#e0ac82", hunter: "#8a5a3c", trader: "#b97f56", smith: "#c98f68" }[who] || "#d9a57c", elf: "#ecc9a4", dwarf: "#d99b74", orc: "#7d9a62" }, race);
  const cloth = { child: "#a88a4e", "woman farmer": "#a4532f", "man farmer": "#4d6b86", elder: "#7a6a58", smith: "#5b4336", hunter: "#4c6b3a", trader: "#8a3f3a", fighter: "#6d6f78" }[who], hair = pick({ human: { "woman farmer": "#6b3f22", elder: "#c9c4b8", hunter: "#2c1d18", fighter: "#3b2a20" }[who] || "#7a4a26", elf: "#d8bd72", dwarf: "#b5562a", orc: "#221f22" }, race);
  const p = new Pix(24, H + 2, 5), cx = 12, head = Math.max(6, H * .27), top = 1, body = top + head - 1, legs = H * .74, skirt = who === "woman farmer" || who === "elder";
  p.r(cx - broad * .32, legs - 1, broad * .26, H - legs, "#4a3527").r(cx + broad * .08, legs - 1, broad * .26, H - legs, "#4a3527");
  p.r(cx - broad / 2, body, broad, legs - body + (skirt ? H * .16 : 0), cloth).r(cx - broad / 2, body, 2, legs - body, "#ffffff22");
  if (skirt && view !== "back") p.r(cx - broad * .22, body + H * .2, broad * .45, H * .34, "#d9c7a0");
  p.r(cx - broad / 2, legs - 4, broad, 1, "#3a281d");
  if (view === "side") p.r(cx - 1, body + 2, 3, H * .28, cloth).r(cx - 1, body + 2 + H * .26, 3, 2, skin);
  else p.r(cx - broad / 2 - 2, body + 1, 2, H * .28, cloth).r(cx + broad / 2, body + 1, 2, H * .28, cloth).r(cx - broad / 2 - 2, body + 1 + H * .26, 2, 2, skin).r(cx + broad / 2, body + 1 + H * .26, 2, 2, skin);
  p.o(cx, top + head / 2, head / 2, head / 2, view === "back" ? hair : skin);
  if (view !== "back") {
    p.r(cx - head / 2, top, head, head * .34, hair);
    if (view === "front") p.r(cx - 2, top + head * .5, 1, 2, INK).r(cx + 1, top + head * .5, 1, 2, INK); else p.r(cx - head / 2, top, head * .4, head * .8, hair).r(cx + 2, top + head * .5, 1, 2, INK);
    if (race === "dwarf" && !child && who !== "woman farmer") p.r(cx - head * .4, top + head * .72, head * .8, H * .2, hair);
    if (race === "orc") p.r(cx - 2, top + head * .8, 1, 2, "#fff4d8").r(cx + 2, top + head * .8, 1, 2, "#fff4d8");
  }
  if (race === "elf") p.r(cx - head / 2 - 2, top + head * .4, 2, 1, skin).r(cx + head / 2, top + head * .4, 2, 1, skin);
  const tool = { elder: "#7a5a34", hunter: "#7a4f28", fighter: "#7a5a34", trader: "#8a6a3a", smith: "#8d9098" }[who];
  if (who === "trader") p.r(cx - broad / 2 - 3, body, 4, H * .32, "#8a6a3a");
  else if (tool || view === "work") { const x = cx + broad / 2 + 3; p.r(x, who === "smith" ? H * .45 : H * .22, 1, who === "smith" ? 6 : H * .74, "#7a5a34"); if (who === "fighter") p.r(x - 1, H * .14, 2, 4, "#c9ced6"); if (who === "smith" || view === "work" && !tool) p.r(x - 2, who === "smith" ? H * .42 : H * .22, 5, 3, "#8d9098"); }
  return p.done();
}
const TREES = { "oak": ["#2f5a2b", "#43793a", "#6aa04c"], "oak autumn": ["#8a4a1e", "#c1702a", "#e2a03c"], "oak snow": ["#8fa9b8", "#cfdde4", "#ffffff"], "birch": ["#4f7a34", "#6d9a42", "#9bc25c"] };
const DRAW = {
  tree(n) { const p = new Pix(84, 112, 7), birch = n === "birch"; p.r(38, 70, birch ? 5 : 9, 41, birch ? "#e4e0d2" : "#5f4128").r(38, 70, 2, 41, birch ? "#b9b4a4" : "#7b5836"); if (birch) for (let i = 0; i < 6; i++) p.r(39 + i % 2 * 2, 76 + i * 6, 2, 1, "#4b4540"); else p.r(33, 106, 19, 5, "#5f4128"); const c = TREES[n]; p.blobs(42, 38, birch ? 25 : 38, 35, c, 150).blobs(24, 56, birch ? 10 : 20, 16, c, 40).blobs(60, 54, birch ? 11 : 20, 17, c, 40); return p.done(); },
  pine() { const p = new Pix(60, 128, 3); p.r(26, 104, 8, 23, "#553a25"); for (let i = 0; i < 5; i++) { const w = 22 + i * 9, y = i * 20; p.tri(30 - w / 2, y, w, 34, i % 2 ? "#28503a" : "#2f5d42"); for (let k = 0; k < 9; k++) p.r(30 - w / 2 * p.rnd(), y + 10 + p.rnd() * 22, 3, 1, "#4d8258"); } return p.done(); },
  dead() { // bare winter branches
    const p = new Pix(72, 96, 8), limb = (x, y, a, len, w) => { for (let i = 0; i < len; i++) p.r(x + Math.cos(a) * i - w / 2, y + Math.sin(a) * i, w, 1.4, w > 3 && i % 5 === 0 ? "#7d6a59" : "#665445"); const X = x + Math.cos(a) * len, Y = y + Math.sin(a) * len; if (len > 7) { limb(X, Y, a - .35 - p.rnd() * .35, len * .7, Math.max(1, w * .62)); limb(X, Y, a + .35 + p.rnd() * .35, len * .7, Math.max(1, w * .62)); } };
    p.r(30, 92, 12, 4, "#665445"); limb(36, 95, -1.57, 30, 7); limb(36, 74, -2.4, 17, 3); limb(36, 70, -.75, 16, 3); return p.done();
  },
  bush(c, dots) { const p = new Pix(24, 18, 9); p.blobs(12, 10, 11, 8, c, 40); if (dots) for (let i = 0; i < 12; i++) p.r(3 + p.rnd() * 17, 4 + p.rnd() * 11, 2, 2, dots); return p.done(); },
  rock(w, h, c = ["#6f6a66", "#8d8781", "#b3ada4"], dots) { const p = new Pix(w, h, 21); p.blobs(w / 2, h * .62, w / 2 - 1, h * .38, c, 26).blobs(w * .42, h * .42, w * .32, h * .36, c, 18); if (dots) for (let i = 0; i < 9; i++) p.r(3 + p.rnd() * (w - 8), h * .35 + p.rnd() * h * .5, 3, 2, dots); return p.done(); },
  crop(n) {
    const [, k, s] = n.match(/(.*) (\d)/), p = new Pix(19, k === "wheat" ? 20 : 14, 4), st = +s;
    for (let r = 0; r < 3; r++) for (let i = 0; i < 4; i++) {
      const x = 2 + i * 5 - r % 2, y = p.h - 9 + r * 4;
      if (k === "wheat") { if (st === 1) p.r(x, y + 2, 1, 2, "#7fae4a"); else if (st === 2) p.r(x, y - 4, 1, 8, "#6d9a42").r(x + 2, y - 3, 1, 7, "#8cb854"); else if (st === 3) p.r(x, y - 8, 1, 12, "#c79a3a").r(x - 1, y - 9, 3, 4, "#eac45c").r(x + 2, y - 6, 2, 3, "#d9ac44"); else p.r(x, y + 2, 1, 2, "#c9a863"); }
      else if (st === 4) p.r(x, y + 2, 2, 1, "#6b4a2d");
      else { const q = st, roots = k === "roots"; p.o(x + 1, y + 3 - q / 2, q * (roots ? .8 : 1), q * .9, roots ? "#5c9040" : "#7fb35a").r(x, y + 3 - q, 1, 1, "#b7dc83"); if (roots && st === 3) p.r(x, y + 3, 2, 1, "#c65f3a"); }
    } return p.done();
  },
  beast(n) {
    const o = { sheep: [20, 14, "#e8e2d0", "#3c3533"], cow: [36, 24, "#8c5a37", "#8c5a37"], pig: [20, 13, "#d9927e", "#d9927e"], horse: [36, 30, "#7a4f30", "#7a4f30"], dog: [15, 11, "#a9793f", "#a9793f"], deer: [24, 23, "#a56a3a", "#a56a3a"], rabbit: [8, 7, "#a08a70", "#a08a70"], boar: [22, 15, "#4f3d33", "#4f3d33"], wolf: [24, 15, "#6e7179", "#7f838c"], bear: [33, 22, "#54392a", "#54392a"], chicken: [8, 7, "#f0e6cf", "#f0e6cf"], "ox cart": [70, 30, "#6e4a30", "#6e4a30"] }[n] || [40, 40, "#5a6b58", "#5a6b58"];
    const [w, h, c, f] = o, p = new Pix(w + 4, h + 6), leg = Math.max(1, w * .08); for (const x of [.18, .32, .62, .76]) p.r(w * x, h * .6, leg, h * .4 + 4, n === "sheep" ? "#3c3533" : c);
    p.o(w * .45, h * .5 + 2, w * .4, h * .3, c).o(w * .42, h * .4 + 2, w * .3, h * .16, "#ffffff2e").o(w * .87, h * .3 + 2, w * .13, h * .2, f).r(w * .9, h * .25 + 2, 1, 1, INK);
    if (n === "deer") p.r(w * .82, 0, 1, 5, "#7b5836").r(w * .92, 0, 1, 5, "#7b5836").r(w * .74, 1, 3, 1, "#7b5836"); if (n === "chicken") p.r(w * .85, 1, 2, 1, "#c8402c").r(w, h * .3 + 2, 2, 1, "#e2a03c"); if (n === "rabbit") p.r(w * .8, 0, 1, 3, c).r(w * .95, 0, 1, 3, c); if (n === "wolf" || n === "dog") p.r(0, h * .3, 3, 2, c).r(w * .82, h * .1, 2, 2, f); return p.done();
  },
  bed(double) { const w = double ? 30 : 15, p = new Pix(w, 33); p.r(0, 0, w, 32, "#6b4527").r(1, 3, w - 2, 27, "#d8ccb0").r(1, 12, w - 2, 18, double ? "#8f3f35" : "#4d6b86").r(1, 12, w - 2, 2, "#e6dcc4"); for (let i = 0; i < (double ? 2 : 1); i++) p.r(2 + i * 14, 4, 11, 6, "#f4ecd8"); return p.done(); },
  hearth(big) { const p = new Pix(30, 34, 6); p.r(0, 8, 30, 26, "#7c766f").r(9, 0, 12, 10, "#6f6a66"); for (let i = 0; i < 22; i++) p.r(p.rnd() * 27, 9 + p.rnd() * 22, 4, 2, i % 2 ? "#948d84" : "#645f5b"); p.r(6, 16, 18, 18, "#241a18").o(15, 28, 6, 6, "#d9531e").o(15, 29, 4, 4, "#f59a2c").o(15, 31, 2, 2, "#ffe07a").r(7, 32, 16, 2, "#5a3a22"); if (big) p.r(24, 14, 6, 3, "#a5793f"); return p.done(); },
  table(w, extra) { const p = new Pix(w, 20); p.r(0, 4, w, 8, "#a5763f").r(0, 4, w, 2, "#c1904f").r(1, 12, 2, 8, "#6b4527").r(w - 3, 12, 2, 8, "#6b4527"); if (extra) p.r(5, 1, 5, 4, "#c9ced6").r(16, 2, 7, 2, "#7a5a34").r(w - 8, 2, 4, 3, "#8f3f35"); else p.o(8, 6, 3, 2, "#e8dcc0").o(w - 9, 7, 3, 2, "#e8dcc0").r(w / 2 - 1, 2, 3, 4, "#8f5a34"); return p.done(); },
  box(w, h, c, bands) { const p = new Pix(w, h); p.r(0, 0, w, h, c).r(0, 0, w, 3, "#ffffff30"); (bands || []).forEach(([x, y, bw, bh, bc]) => p.r(x, y, bw, bh, bc)); return p.done(); },
  fire() { const p = new Pix(26, 24); for (let i = 0; i < 9; i++) { const a = i / 9 * 6.28; p.o(13 + Math.cos(a) * 10, 18 + Math.sin(a) * 4, 2.5, 2, "#8d8781"); } p.r(6, 17, 14, 2, "#5a3a22").r(9, 15, 8, 2, "#6b4527").o(13, 12, 5, 7, "#d9531e").o(13, 13, 3, 5, "#f59a2c").o(13, 15, 2, 3, "#ffe07a"); return p.done(); },
  ruin(n) {
    const c = ["#77807a", "#969d92", "#b8bcab"], s = sizeOf(n), w = Math.round((s.w || 2) * 16), h = Math.round((s.h || (s.w || 2) * .75) * 16), p = new Pix(w, h, n.length);
    const blk = (x, y, bw, bh) => { p.r(x, y, bw, bh, c[1]); for (let j = 0; j < bh; j += 6) for (let i = (j / 6 % 2) * 5; i < bw; i += 11) p.r(x + i, y + j, 1, 6, c[0]).r(x + i, y + j, Math.min(11, bw - i), 1, c[0]); p.r(x, y, 2, bh, c[2]); };
    if (/arch/.test(n)) { blk(2, 10, w * .22, h - 10); blk(w * .74, h * .3, w * .22, h * .7); blk(2, 2, w * .62, h * .24); } else if (/tower/.test(n)) { blk(w * .1, h * .2, w * .78, h * .8); blk(w * .1, 0, w * .3, h * .3); p.r(w * .4, h * .7, w * .2, h * .3, "#2b2a2c"); }
    else if (/statue/.test(n)) { blk(4, h - 12, w - 8, 12); p.o(w / 2, h * .2, 6, 7, c[2]).r(w / 2 - 8, h * .32, 16, h * .42, c[1]); } else if (/temple|dome/.test(n)) { blk(0, h - 10, w, 10); for (let i = 0; i < 5; i++) blk(6 + i * (w - 20) / 4, h * (.3 + (i % 3) * .1), 9, h * .65); if (/dome/.test(n)) p.o(w * .45, h * .35, w * .36, h * .3, c[1]); else blk(4, h * .16, w * .6, 11); }
    else if (/stones/.test(n)) for (let i = 0; i < 4; i++) blk(3 + i * w * .24, h * (.1 + i % 2 * .22), w * .14, h * (.86 - i % 2 * .2)); else if (/mosaic|road/.test(n)) { for (let y = 0; y < h; y += 5) for (let x = 0; x < w; x += 5) if (p.rnd() > .15) p.r(x, y, 4, 4, ["#b8a47e", "#5f8a94", "#a4532f", "#d9c7a0"][Math.floor(p.rnd() * 4)]); }
    else if (/relic/.test(n)) { blk(2, h - 9, w - 4, 9); p.o(w / 2, h * .38, 6, 7, "#58d6d6").o(w / 2, h * .34, 3, 4, "#d8ffff"); } else if (/fountain/.test(n)) { p.o(w / 2, h * .7, w / 2 - 1, h * .28, c[0]).o(w / 2, h * .64, w / 2 - 5, h * .18, "#5b615c"); blk(w / 2 - 4, h * .15, 8, h * .5); }
    else { blk(0, h * .25, w, h * .75); if (/door|vault|stair/.test(n)) p.r(w * .28, h * .42, w * .44, h * .58, "#33302f").r(w * .48, h * .42, 2, h * .58, "#6f6a66"); }
    for (let i = 0; i < 16; i++) p.r(p.rnd() * w, h * .3 + p.rnd() * h * .7, 4, 2, "#5b8a45aa"); return p.done();
  },
  crystal() { const p = new Pix(20, 26); p.o(10, 23, 9, 3, "#5d5a62"); for (const [x, h] of [[3, 12], [8, 23], [13, 15]]) p.tri(x, 24 - h, 5, 6, "#a8efff").r(x, 30 - h, 5, h - 7, "#4db4dc").r(x, 30 - h, 1, h - 7, "#d8ffff"); return p.done(); },
};
function placeholder(n) {
  if (RACES.some(r => n.startsWith(r + " "))) return drawPerson(n);
  if (TREES[n]) return DRAW.tree(n);
  if (/^(wheat|cabbages|roots) \d/.test(n)) return DRAW.crop(n);
  if (/^berry bush/.test(n)) return DRAW.bush(["#33612f", "#477a3a", "#6aa04c"], { 3: "#b3262f" }[n.slice(-1)]);
  if (SHEETS[14][1].includes(n)) return DRAW.beast(n);
  if (SHEETS[11][1].includes(n)) return DRAW.ruin(n);
  switch (n) {
    case "pine": return DRAW.pine(); case "dead tree": return DRAW.dead(); case "leafy bush": return DRAW.bush(["#3c6b33", "#52863f", "#7db257"]);
    case "boulder": return DRAW.rock(22, 17); case "rocky outcrop": return DRAW.rock(54, 40); case "iron ore": return DRAW.rock(26, 22, undefined, "#a4532f"); case "copper ore": return DRAW.rock(26, 22, undefined, "#3f9c86"); case "glowing crystal": return DRAW.crystal();
    case "mushrooms": { const p = new Pix(10, 8); return p.r(2, 4, 2, 4, "#efe4cc").r(7, 5, 1, 3, "#efe4cc").o(3, 3, 3, 2, "#a8452f").o(7, 4, 2, 1.5, "#c9683f").done(); }
    case "reeds": { const p = new Pix(16, 22); for (let i = 0; i < 7; i++) p.r(1 + i * 2, 4 + i % 3 * 3, 1, 20, "#7d8f45").r(1 + i * 2, 2 + i % 3 * 3, 1, 5, i % 2 ? "#7a4f28" : "#93a552"); return p.done(); }
    case "tree stump": { const p = new Pix(15, 11); return p.r(1, 4, 13, 7, "#6b4a2d").o(7, 4, 7, 3, "#d0a468").o(7, 4, 4, 1.6, "#a97c47").done(); }
    case "fallen log": { const p = new Pix(38, 10); return p.r(3, 1, 34, 8, "#6b4a2d").r(3, 1, 34, 2, "#8a6440").o(4, 5, 3, 4, "#d0a468").done(); }
    case "campfire": return DRAW.fire(); case "single bed": return DRAW.bed(false); case "double bed": return DRAW.bed(true); case "stone hearth with a fire": return DRAW.hearth(false); case "smith's forge hearth": return DRAW.hearth(true); case "bread oven": return DRAW.hearth(false);
    case "dining table": return DRAW.table(30); case "workbench with tools": case "alchemy table": return DRAW.table(31, true); case "feasting table": return DRAW.table(70);
    case "bench": return DRAW.box(27, 7, "#8a6036", [[1, 4, 2, 3, "#5a3a22"], [24, 4, 2, 3, "#5a3a22"]]); case "stool": return DRAW.box(8, 8, "#8a6036", [[1, 3, 2, 5, "#5a3a22"], [5, 3, 2, 5, "#5a3a22"]]);
    case "wooden chest": return DRAW.box(15, 12, "#7a4f28", [[0, 5, 15, 1, "#3a281d"], [6, 4, 3, 4, "#c9a24a"]]); case "barrel": return DRAW.box(12, 16, "#8a6036", [[0, 4, 12, 1, "#5b5f66"], [0, 11, 12, 1, "#5b5f66"], [4, 0, 1, 16, "#6b4527"], [8, 0, 1, 16, "#6b4527"]]);
    case "shelf with jars": return DRAW.box(16, 26, "#6b4527", [[1, 3, 14, 6, "#3a281d"], [1, 11, 14, 6, "#3a281d"], [1, 19, 14, 6, "#3a281d"], [2, 4, 3, 5, "#b0643a"], [7, 5, 3, 4, "#c9b98a"], [11, 4, 3, 5, "#5f8a94"], [3, 12, 4, 5, "#8f3f35"], [9, 13, 4, 4, "#d9c7a0"], [2, 21, 5, 4, "#a5763f"], [9, 20, 4, 5, "#7d9a62"]]);
    case "bookshelf": case "weapon rack": return DRAW.box(20, 26, "#5a3a22", [[2, 3, 2, 22, "#c9ced6"], [7, 3, 2, 22, "#9a7a4a"], [12, 3, 2, 22, "#c9ced6"], [16, 3, 2, 22, "#8f3f35"], [0, 9, 20, 2, "#3a281d"]]);
    case "grain sacks": { const p = new Pix(17, 18); return p.o(5, 12, 5, 6, "#c9ad78").o(12, 12, 5, 6, "#b99a62").o(8, 7, 5, 6, "#dcc48f").r(7, 1, 3, 2, "#8a6a3a").done(); }
    case "baby's cradle": return DRAW.box(13, 12, "#8a6036", [[1, 1, 11, 5, "#f4ecd8"], [4, 1, 4, 3, "#e0ac82"], [1, 5, 11, 3, "#4d6b86"]]); case "anvil": { const p = new Pix(16, 13); return p.r(1, 0, 14, 5, "#6d7078").r(1, 0, 14, 1, "#a7abb5").r(5, 5, 6, 3, "#55585f").r(3, 8, 10, 5, "#6b4527").done(); }
    case "woven rug seen from above": return DRAW.box(30, 15, "#8f3f35", [[2, 2, 26, 11, "#c9a24a"], [4, 4, 22, 7, "#8f3f35"], [11, 6, 8, 3, "#e6dcc4"]]); case "standing lantern": return DRAW.box(5, 20, "#5a3a22", [[0, 0, 5, 6, "#ffd36b"]]);
    case "stone well": { const p = new Pix(32, 38); return p.r(3, 8, 3, 22, "#6b4527").r(26, 8, 3, 22, "#6b4527").tri(0, 0, 32, 10, "#a5763f").r(1, 24, 30, 13, "#8d8781").o(16, 24, 14, 4, "#b3ada4").o(16, 24, 11, 3, "#1f2f3c").done(); }
    case "small wayside shrine": return DRAW.box(24, 34, "#8d8781", [[0, 0, 24, 8, "#8a4a2a"], [6, 13, 12, 14, "#33302f"], [10, 20, 4, 5, "#ffd36b"]]);
    default: { const s = sizeOf(n), w = Math.min(160, (s.w || s.h) * 16), h = (s.h || s.w * .8) * 16; return DRAW.box(w, Math.min(160, h), SHEETS[10][1].includes(n) || SHEETS[9][1].includes(n) ? "#a5763f" : "#8a6036", [[0, 0, w, h * .45, "#c39a4a"], [w * .42, h * .62, w * .16, h * .4, "#4a3222"]]); }
  }
}

// ---- cutting sprite sheets up ---------------------------------------------------------------
// Everything comes from pixel.js. What has no drawing there yet falls back to the simple stand-ins above.
const stand = {};
export function pic(name, v = 0, f = 0) {
  const t = thing(name, v, f); if (t) return t; const m = name.match(/^(human|elf|dwarf|orc) (.*) (front|side|back|work)$/);
  if (m) { const k = m[2].replace("woman ", "").replace("man ", ""); return figure(looksOf({ id: name.replace(/ \w+$/, ""), race: m[1], sex: /woman|child/.test(m[2]) ? "f" : "m", age: k === "child" ? 8 : k === "elder" ? 70 : 32, role: k }), m[3], 0, { smith: "craft", hunter: "hunt" }[k] || "farm"); }
  if (!stand[name]) { const c = placeholder(name); stand[name] = { c, ax: c.width / 2, ay: c.height, tall: c.height - 2, wide: c.width - 2 }; } return stand[name];
}
// Draw something standing on (x, y). px is the size of one tile, and 16 is one to one.
export function draw(ctx, name, x, y, px = 16, { flip = false, alpha = 1, v = 0, f = 0 } = {}) { return stamp(ctx, pic(name, v, f), x, y, px / 16, flip, alpha); }
export function stamp(ctx, s, x, y, k = 1, flip = false, alpha = 1) {
  const w = s.c.width * k, h = s.c.height * k, X = Math.round(x - (flip ? s.c.width - s.ax : s.ax) * k), Y = Math.round(y - s.ay * k); if (alpha < 1) ctx.globalAlpha = alpha;
  if (flip) { ctx.save(); ctx.translate(X + w, Y); ctx.scale(-1, 1); ctx.drawImage(s.c, 0, 0, w, h); ctx.restore(); } else ctx.drawImage(s.c, X, Y, w, h); if (alpha < 1) ctx.globalAlpha = 1; return s;
}
