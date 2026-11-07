# Spec: Photo-like 3D view of the real room

- **Issue:** none
- **Status place:** `plan.md` checkboxes

## Goal

The 3D view shows the room as close to a phone photo as a browser can render it.

## Scope

- **In:**
  - Live view: current three.js, physically based materials, procedural textures (oak grain, fabric weave, rug pile, plaster), rounded edges, image-based light, retuned Day / Evening / Night / Main moods.
  - Photo button: path-traces the current camera into a still (light bounces, soft shadows). Save as PNG.
  - Eye-height camera view (160 cm), like a phone photo from the door.
  - Room shell upgrade: parquet with grain and gaps, skirting, door frames and handles, window frames with sill and sky outside.
  - Detailed models for every item in `nabytek.md`: VILHATTEN with 2 HAMPHULT handles, ANKARUDDEN, KALLAX 4×4 white-stained oak, HUNDESTED, UDSBJERG (beige + grey), MUNKEBO pair, Hornbach oak top on 2 ARCHITEKT trestles, desk rugs (TIPHEDE, MORUM ×2), bed rugs (Pouffy, ÄRENDE, Ayyildiz Life, LINDKNUD), curtains (DYTÅG, LENDA), bedding (KÄRRDUNÖRT, DAGGBJÖRNBÄR, RODGERSIA).
  - Owned pieces (bed, piano, black desk, office chair, lamps, TV, plants, nightstand): generic types, upgraded to the same realism.
  - Catalogue trimmed to the `nabytek.md` items. The rest of `products.js` goes.
  - Bedding becomes pickable on the bed.
- **Out:**
  - Shop photos as textures (copyright; patterns are drawn in code to match them).
  - Downloaded 3D models (GLTF) of products.
  - Path tracing in AR.
  - New layouts.

## Decisions

### Live raster view plus an on-demand path-traced still (lasting)

Real-time WebGL cannot give bounced light and soft contact shadows at photo quality. A path tracer can, but needs seconds per image. So the live view stays fast for editing, and the Photo button renders the still.

### three.js 0.186.1, three-gpu-pathtracer 0.0.27, three-mesh-bvh 0.9.16 from jsDelivr via an import map (lasting)

r128 has no path tracer support and its `examples/js` globals are gone in current three. These are the newest versions at least two weeks old that fit each other's peer ranges. The main script becomes an ES module. The core script stays a classic script, so `node check.js` still runs it.

### Textures are procedural canvases, not image files (lasting)

No build step and no asset files stay true. Colours come from the product data, so one texture function serves every colour.

### Catalogue holds only the items to buy (run-only)

User asked to drop products not in `nabytek.md`. Layout `W2 · Kaspian` goes with them. Saved browser layouts that point at a dropped product fall back to the generic piece.

## Acceptance

- `node check.js` passes.
- Live view loads in Chrome with no console errors in all four moods.
- Photo button gives a clean still in under ~30 s on a laptop GPU. Save downloads a PNG.
- Each `nabytek.md` item is pickable and shows its features in 3D (door/drawer layout, handles, shapes, rug and bedding patterns, curtain weave).
- AR still starts and places furniture (code path unchanged; not testable on a laptop).

## Open questions

- Photos of the real room (floor, walls, windows, radiator, door) would make the shell match. Can you add 2–3 phone photos? Without them I keep today's assumptions: light parquet, off-white walls, white panelling under the windows.
