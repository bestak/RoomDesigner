# Plan: Photo-like 3D view

## Goal
Upgrade the 3D view to photo-like quality and trim the catalogue to `nabytek.md`.

## Context
- **Spec:** `spec.md`
- **Base commit:** `53c3651`
- All tasks are `inline`: one HTML file, verified in Chrome by screenshots.

## Task Sequence

- [x] **T1 — Catalogue.** Fetch the missing IKEA/JYSK items with `details.py`. Add Hornbach, Bauhaus, Breno, Bonami by hand. Drop rows not in `nabytek.md` from `build_products.py`. Add a `bedding` list. Remove layout W2. Update `check.js`. Verify: `python3 tools/build_products.py && node check.js`.
- [ ] **T2 — three upgrade.** Import map, main script as module, port r128 calls (OrbitControls, RectAreaLight, colour space, light units). Same look as before. Verify: Chrome, no console errors, AR button code intact.
- [ ] **T3 — Light and shell.** Tone mapping, env light, procedural textures, parquet, skirting, door and window detail, sky. Retune the four moods. Eye-height view. Verify: screenshots in each mood.
- [ ] **T4 — Furniture.** Rounded, textured builders for all types. Detailed models for the `nabytek.md` items. Bedding pick and patterns. Verify: screenshot each item.
- [ ] **T5 — Photo mode.** Path tracer on the current camera, progress, Save PNG. Verify: still converges, file saves.
- [ ] **T6 — Docs.** README, `docs/decisions/`, new screenshot, delete this run folder.

## Open Questions
- See `spec.md`.
