// node check.js: swaps every product in products.js into every matching piece of every built-in layout.
// Each swap has to stay inside the room, and going back to generic has to restore the piece.
const fs = require('fs'), assert = require('assert');
const core = fs.readFileSync(__dirname + '/room.html', 'utf8').match(/<script id="core">([\s\S]*?)<\/script>/)[1];
global.window = {}; require('./products.js');
const { PRESETS, P, applyProduct, catOf, aabb, ROOM, ACCENT, GUIDE, themed, greenery, issues, PAL, GEM, power, along, toWall, DEFAULT_SOCKETS, align, AR_PTS, fixings, WALLS, EDOOR, FRAME, walkFree, seatNear, distTo } = new Function(core + '; return { PRESETS, P, applyProduct, catOf, aabb, ROOM, ACCENT, GUIDE, themed, greenery, issues, PAL, GEM, power, along, toWall, DEFAULT_SOCKETS, align, AR_PTS, fixings, WALLS, EDOOR, FRAME, walkFree, seatNear, distTo };')();
{ // AR: place the plan corners with a known transform the way three does, then align() has to recover it
  const yaw = 2.5, pos = { x: 1.2, y: -1.4, z: -0.7 }, c = Math.cos(yaw), s = Math.sin(yaw);
  const [h1, h2] = AR_PTS.map(p => ({ x: pos.x + (p.x * c + p.y * s) / 100, y: pos.y, z: pos.z + (p.y * c - p.x * s) / 100 }));
  const a = align(AR_PTS[0], AR_PTS[1], h1, h2);
  assert(Math.abs(Math.sin(a.yaw - yaw)) < 1e-9 && Math.cos(a.yaw - yaw) > 0 && Math.abs(a.measured - ROOM.w) < 1e-9, 'AR alignment angle');
  for (const k of 'xyz') assert(Math.abs(a.pos[k] - pos[k]) < 1e-9, `AR alignment ${k}`);
}
{ // walk mode: furniture and walls block you, E finds the seat; a bed seats you on its near edge
  const bed = P('bed', 254, 472.5, 90), chair = P('chair', 270, 90, 270), rug = P('rug', 178, 280), list = [bed, chair, rug];
  assert(walkFree(list, 178, 280) && !walkFree(list, 254, 472.5) && !walkFree(list, 10, 280), 'walk collision');
  const s = seatNear(list, 254, 393);
  assert(s.it === bed && distTo(bed, s.x, s.y) === 0 && Math.abs(s.y - 448) < 1e-9 && Math.abs(s.x - 254) < 1e-9, 'bed seat spot');
  assert(seatNear(list, 270, 140).it === chair && !seatNear(list, 178, 280), 'chair seat');
}
const styleKeys = [PAL, GEM, ACCENT, GUIDE].flatMap(Object.keys);
assert.equal(new Set(styleKeys).size, styleKeys.length, 'two styles share a key, the Style menu would pick the wrong one');

for (const p of Object.values(window.PRODUCTS).flat()) {
  for (const k of ['w', 'd', 'h']) assert(p[k] === undefined || p[k] > 0, `${p.id}: bad ${k}`);
  assert(/^#[0-9A-F]{6}$/i.test(p.color) && (p.price === null || Number.isInteger(p.price)) && p.url && p.img, `${p.id}: bad data`);
}
let n = 0;
for (const list of Object.values(PRESETS)) for (const orig of list) for (const p of window.PRODUCTS[catOf(orig)] || []) {
  const it = applyProduct(structuredClone(orig), p), b = aabb(it);
  if (orig.type === 'curtains') assert(it.x === orig.x && it.y === orig.y, `${p.id} moved the window curtains`); // they hang on the wall line
  else assert(b.x0 > -.01 && b.y0 > -.01 && b.x1 < ROOM.w + .01 && b.y1 < ROOM.d + .01, `${p.id} goes through a wall in place of ${orig.id}`);
  applyProduct(it, null);
  for (const k of ['name', 'w', 'd', 'h', 'color', 'color2']) assert.equal(it[k], (orig.base || orig)[k], `${p.id} -> generic changed ${k} of ${orig.id}`);
  n++;
}
// built-in layouts with real products: every pick exists, and none of them has a hard problem
for (const [name, list] of Object.entries(PRESETS)) if (list.some(i => i.pick)) {
  for (const it of list) if (it.pick) assert(window.PRODUCTS[catOf(it)].some(p => p.id === it.pick), `${name}: unknown product ${it.pick}`);
  assert(!issues(list).some(i => i.sev === 'err'), `${name} has a hard problem`);
}
// a wardrobe standing against the wardrobe wall keeps its back on that wall when it gets deeper
const w = applyProduct(P('wardrobe', 327, 284, 90), window.PRODUCTS.wardrobe.find(p => p.d > 58));
assert(Math.abs(aabb(w).x1 - ROOM.w) < .01, 'deeper wardrobe left the wall');
// picked window curtains keep their colour when a style is applied
{ const c = applyProduct(P('curtains', 128.5, ROOM.d, 0), window.PRODUCTS.curtains[0]);
  themed(ACCENT.oliveRonja0, [c]); assert.equal(c.color, window.PRODUCTS.curtains[0].color, 'style recoloured picked curtains'); }
// plants a style adds never create a new problem or warning
let plants = 0;
for (const [name, list] of Object.entries(PRESETS)) for (const pal of Object.values({ ...ACCENT, ...GUIDE })) {
  const l = themed(pal, structuredClone(list)), before = issues(l).length, added = greenery(l, pal.plants, pal);
  assert(added <= pal.plants && issues(l).length <= before, `plants for ${pal.label} add problems in ${name}`);
  plants += added;
}
// cables: everything gets connected, and the tree never needs more cable than a separate cable from each light to its nearest socket
let meters = 0;
for (const [name, list] of Object.entries(PRESETS)) {
  const pw = power(list, DEFAULT_SOCKETS), socks = DEFAULT_SOCKETS.map(k => toWall(k.x, k.y)[1]);
  const star = pw.plugs.reduce((t, p) => t + Math.min(...socks.map(s => along(s, p.s).cost)), 0), tree = pw.runs.reduce((t, r) => t + r.cost, 0);
  assert(pw.runs.length === pw.plugs.length && pw.channel <= pw.cable + 1e-6 && tree <= star + 1e-6, `cabling in ${name}`);
  meters += pw.cable / 100;
}
// wall fixings: every drill point lies on its wall, outside every door and window, and the wardrobe in front of the east door misses the door frame
let holes = 0;
for (const [name, list] of Object.entries(PRESETS)) for (const f of fixings(list)) for (const p of f.pts) {
  const W = WALLS[f.wall];
  assert(p.u > 0 && p.u < W.len && p.z > 0 && p.z < ROOM.h, `${name}: drill point ${p.n} off the ${f.wall} wall`);
  holes++;
}
{ const fx = fixings(PRESETS['W1 · VILHATTEN + ANKARUDDEN (IKEA)']);
  assert.deepEqual(fx.map(f => [f.wall, f.it.type, f.pts.length]), [['west', 'kallax', 2], ['east', 'wardrobe', 2], ['east', 'dresser', 2], ['east', 'tv', 4]], 'W1 fixings');
  assert(fx.every(f => f.pts.every(p => !p.bad)) && fx[1].pts.every(p => p.u < EDOOR.y0 - FRAME || p.u > EDOOR.y1 + FRAME), 'a W1 drill point hits a door or its frame');
  const [k] = fixings([P('kallax', 336.5, 200, 90)]), [d] = fixings([P('dresser', 332, 282, 90)]); // half over the east door, then all of it
  assert(k.pts[1].moved && k.pts[1].u === EDOOR.y0 - FRAME - 3 && !k.pts[0].moved, 'bracket not moved off the door frame');
  assert(d.pts.every(p => p.bad), 'drill point on the door not flagged');
  const [h] = fixings([P('kallax', 20, 280, 270, { h: 147, z: 70 })]); // KALLAX top right behind the heater
  assert(h.wall === 'west' && h.pts.every(p => p.bad && p.on === 'topení'), 'drill point on the heater not flagged'); }
console.log(`ok: ${holes} drill points, ${Object.values(window.PRODUCTS).flat().length} products, ${n} swaps, ${plants} plants placed, ${Math.round(meters)} m of cable planned`);
