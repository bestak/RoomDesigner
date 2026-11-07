# Live raster view plus a path-traced Photo

The 3D view must look like a phone photo of the room. Real-time WebGL can't give bounced light and soft contact shadows at that quality. A path tracer can, but it needs seconds to minutes per image. So the live view stays fast for editing, and the **Photo** button path-traces the current view on demand.

- **Libraries:** three.js 0.186.1, three-gpu-pathtracer 0.0.27 and three-mesh-bvh 0.9.16, loaded from jsDelivr through an import map. They were the newest versions at least two weeks old that fit each other's peer ranges. The 3D code is an ES module. The core script stays a classic script, so `node check.js` can still run it. If the CDN fails, the plan and checks still work.
- **Units:** the scene is modelled in cm inside a group scaled to metres, so lights use physical units. Light sizes and distances are in metres.
- **Textures:** drawn into canvases in code (wood grain, parquet, oak lamellae, fabrics, bedding prints). There is no build step and there are no asset files. Shop photos aren't used as textures because they are copyrighted.
- **Path tracer limits (0.0.27):** clearcoat surfaces render black, and meshes with `castShadow = false` disappear. So no material uses clearcoat, and Photo turns shadows on for every mesh while it builds its scene. Light through translucent lamp shades converges very slowly, so shades are opaque and lamp light leaves through the open top and bottom.
- **Daylight in Photo:** the sky is only the background seen through the windows. Area lights in the window openings carry the daylight, because the tracer samples them much better than a sky that is mostly hidden by walls.
