# Room Planner 565 × 356

A small single-file tool for planning one real room: a draggable top-down plan, a live 3D view, and checks that tell you when a layout doesn't work.

![Room planner showing the plan, a path-traced photo of the room in daylight, and the shopping list](docs/screenshot.png)

## Use it

Open `room.html` in a browser. There's no build step and nothing to install. The 3D view loads three.js and the path tracer from jsDelivr, so it needs an internet connection. The plan and checks work without it.

### AR on a phone

Every push to `main` publishes the planner to GitHub Pages (`.github/workflows/pages.yml`). AR needs HTTPS, so it works there but not from a local file. Open the Pages URL in Chrome on an ARCore phone and press **AR** in the 3D pane. Move the phone slowly so it finds the floor, then tap the floor in the corner where the door wall meets the piano wall, and then in the corner where it meets the wardrobe wall. The furniture appears where the plan puts it. Check the measured distance against 3.56 m, use the 0.5° buttons to fine-tune the rotation, or press Redo. The alignment isn't remembered, so you tap again in each session.

## What it does

- **Plan:** drag, rotate and resize furniture in centimetres. Pieces snap to walls, and each one shows the space it needs in front.
- **3D:** textured models (oak grain, parquet, fabric weave, corduroy, shag pile, bedding prints) under physical light, with Day, Evening, Night and Main light modes. Daylight comes through the windows. Lamps, the ceiling pendant, the TV and LED strips give off real light. *Eye level* and *Corner* show the room the way a phone photo would.
- **Photo:** path-traces the current view into a photo-like still, with bounced light and soft shadows. Day takes about 200 samples (a few minutes on a laptop GPU, usable after ~30 s). Lamp-lit moods need 500, because their light reaches the room by bouncing. Moving the view starts again. *Save PNG* downloads the image.
- **Styles:** one menu recolours the whole room (wood, fabrics, rugs, bedding, curtains) across 29 colour schemes, including six olive variants that compare two bedding sets and how much green to use. Window curtains can be a real product (IKEA DYTÅG).
- **Checks:**
  - Overlaps, pieces blocking the door swing, and furniture in the way of the curtains.
  - A 60 cm walking path from the door to every piece you use.
  - Feng shui: the bed and the main desk placed so you can see who's coming.
  - Lighting: every place you use is lit without the ceiling light.
- **Wall fixings:** below the plan, a drawing of each wall that gets drilled, as seen from inside the room. It shows every hole for the wardrobe, chest, KALLAX and TV mount, with its distance from the corner and its height. A see-through 3D view shows only those pieces, and a table lists the hardware and the manual step for each one. Each view saves as a PNG, and *Print / PDF* prints just this section, to send to the landlord. It follows the current layout. IKEA's manuals give no hole distances, so the holes are worked out from the furniture size (±2 cm). Mark them through the bracket before drilling.
- **Layouts:** ready-made suggestions plus your own, saved in the browser. *W1 · VILHATTEN + ANKARUDDEN* shows the shopping list in place. Use Export / import to move them between browsers or back them up as JSON.
- **Real products:** only the pieces on the shopping list (IKEA, JYSK, Hornbach, Bauhaus, Breno, Bonami). Select a piece and switch it between its generic form and a real product. A product brings its real size, colours and a 3D model made to look like its photo, and the checks run on the new size. A bed also picks its bedding. The shopping list adds up the price of everything you've picked.

## How it's built

Everything lives in `room.html`:

- **`<script id="core">`:** the room, the furniture catalogue, the layouts and all checks. It has no DOM access, so it can run on its own in Node.
- **Main script:** the SVG plan and the side panel.
- **Module script:** the three.js scene and the Photo path tracer. Textures are drawn in code, so there are no image files.

The products live in `products.js`, one list per kind of piece. Each product has its shop link, a photo, the price, W×D×H, colours and `look` hints for its 3D shape. Each product shows the date its price was checked. `node check.js` swaps every product into every built-in layout and fails if one ends up outside the room or doesn't swap back cleanly.

### Adding or refreshing products

The scripts in `tools/` use only the Python standard library and macOS `sips`:

- `ikea_search.py` searches IKEA CZ and `bazos.py` searches Bazoš near Prague, to find candidates.
- `details.py` fetches an IKEA or JYSK product page (name, price, W×D×H, photo, main colours) for each `category url` line in a text file.
- `build_products.py` merges the fetched data in `tools/data/` with its hand-checked table (size, colours, `look`) and writes `products.js`.

To add a product, fetch it into `tools/data/extra.jsonl` with a new number (`START=301 python3 tools/details.py new.txt >> tools/data/extra.jsonl`), check the photo in `tools/img/`, add a row for it to the table in `build_products.py`, then run `python3 tools/build_products.py` and `node check.js`. Products from other shops are added to `extra.jsonl` by hand, since `details.py` reads only IKEA and JYSK pages.

Room and furniture sizes are the real measurements of one room. For another room, change `ROOM`, `DOOR`, `EDOOR` and `WINDOWS` at the top of the core script. The built-in layouts are placed for this room and won't fit anywhere else.

Built with help from Claude Code.
