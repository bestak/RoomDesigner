#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "matplotlib", "pillow"]
# ///
"""Coarse 3D warm-up simulation of the room with the wall heater.

Boussinesq air flow on a 10 cm MAC grid (semi-Lagrangian advection, DCT pressure solve),
heater split into convective heat (into the air at its face) and radiant heat (absorbed by
room surfaces by view factor). Surfaces have thermal mass; the window wall loses heat outside.
Solid furniture from a room.html layout export blocks the air. Compares layouts at two probes:
the air above the bed and above the dresser (where the thermostat sits).

Run: uv run tools/heat_sim.py export/bed_left.json export/bed_right.json --power 1000 --radiant 0.6 --out export/heat
"""
import argparse
import base64
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.fft import dctn, idctn
from scipy.ndimage import map_coordinates

ROOM = (3.56, 5.65, 2.87)  # x west→east, y door wall→window wall, z up (room.html ROOM)
HEATER = dict(y0=1.755, y1=3.755, z0=1.56, z1=2.36)  # on west wall x=0 (room.html HEATER)
WINDOWS = [(0.69, 1.67), (1.88, 2.86)]  # x ranges on window wall, z 1.00–2.28
WIN_Z = (1.00, 2.28)
RHO_CP = 1.2 * 1005.0
G, NU = 9.81, 2e-4  # NU: effective turbulent viscosity = diffusivity at 10 cm cells


def args_():
    p = argparse.ArgumentParser()
    p.add_argument("layouts", nargs="+", help="room.html layout exports (JSON with 'current')")
    p.add_argument("--power", type=float, default=1000, help="heater power, W")
    p.add_argument("--radiant", type=float, default=0.6, help="radiant share of power, 0–1")
    p.add_argument("--minutes", type=float, default=120)
    p.add_argument("--t0", type=float, default=16.0, help="start temperature of air and surfaces, °C")
    p.add_argument("--tout", type=float, default=0.0, help="outdoor temperature, °C")
    p.add_argument("--dx", type=float, default=0.1)
    p.add_argument("--dt", type=float, default=1.0)
    p.add_argument("--h", type=float, default=3.0, help="surface–air convective coefficient, W/m²K")
    p.add_argument("--mass", type=float, default=0.02, help="active surface layer, m of plaster/brick")
    p.add_argument("--u-glass", type=float, default=2.5, help="window U, W/m²K (old double box window ≈ 2.5)")
    p.add_argument("--u-wall", type=float, default=1.3, help="outside wall U, W/m²K (old uninsulated brick ≈ 1.3)")
    p.add_argument("--out", default="export/heat")
    return p.parse_args()


class Room:
    def __init__(s, a, boxes=()):
        s.a, s.dx = a, a.dx
        s.n = nx, ny, nz = [round(L / a.dx) for L in ROOM]
        s.L = np.array(s.n) * a.dx
        s.T = np.full((nx, ny, nz), a.t0)
        s.u, s.v, s.w = np.zeros((nx + 1, ny, nz)), np.zeros((nx, ny + 1, nz)), np.zeros((nx, ny, nz + 1))
        s.off = dict(c=(.5, .5, .5), u=(0, .5, .5), v=(.5, 0, .5), w=(.5, .5, 0))
        s.pos = {k: s._grid(f.shape, s.off[k]) for k, f in dict(c=s.T, u=s.u, v=s.v, w=s.w).items()}
        k = [np.arange(m) for m in s.n]
        eig = sum(((2 * np.cos(np.pi * kk / m) - 2) / a.dx**2).reshape([-1 if i == d else 1 for i in range(3)])
                  for d, (kk, m) in enumerate(zip(k, s.n)))
        eig[0, 0, 0] = 1.0
        s.eig = eig
        s._surfaces()
        s.solid = np.zeros(s.n, bool)
        for b in boxes:
            s.solid[s.cells(b)] = True
        sol = np.pad(s.solid, 1, constant_values=False)
        s.block_u = sol[1:, 1:-1, 1:-1] | sol[:-1, 1:-1, 1:-1]
        s.block_v = sol[1:-1, 1:, 1:-1] | sol[1:-1, :-1, 1:-1]
        s.block_w = sol[1:-1, 1:-1, 1:] | sol[1:-1, 1:-1, :-1]

    def cells(s, box):
        """Index slices of the cells whose centres lie in box = (x0, x1, y0, y1, z0, z1) in m."""
        return tuple(slice(max(0, round(lo / s.dx)), min(n, round(hi / s.dx)))
                     for lo, hi, n in zip(box[::2], box[1::2], s.n))

    def _grid(s, shape, off):
        idx = np.meshgrid(*[np.arange(m) for m in shape], indexing="ij")
        return [(i + o) * s.dx for i, o in zip(idx, off)]

    def _surfaces(s):
        """Surface nodes for the 6 walls: centre coords, normal, the air cell next to them."""
        a, dx, (nx, ny, nz) = s.a, s.dx, s.n
        cx, cy, cz = [(np.arange(m) + .5) * dx for m in s.n]
        S = {}
        def face(name, A, B, fixed, normal, cell):
            U, V = np.meshgrid(A, B, indexing="ij")
            S[name] = dict(UV=(U, V), fixed=fixed, normal=np.array(normal), cell=cell)
        face("floor", cx, cy, ("z", 0.0), (0, 0, 1), (slice(None), slice(None), 0))
        face("ceiling", cx, cy, ("z", s.L[2]), (0, 0, -1), (slice(None), slice(None), nz - 1))
        face("west", cy, cz, ("x", 0.0), (1, 0, 0), (0, slice(None), slice(None)))
        face("east", cy, cz, ("x", s.L[0]), (-1, 0, 0), (nx - 1, slice(None), slice(None)))
        face("door", cx, cz, ("y", 0.0), (0, 1, 0), (slice(None), 0, slice(None)))
        face("window", cx, cz, ("y", s.L[1]), (0, -1, 0), (slice(None), ny - 1, slice(None)))
        C_wall = 1800 * 900 * a.mass
        for name, f in S.items():
            U, V = f["UV"]
            f["xyz"] = s._xyz(f["fixed"], U, V)
            f["Ts"] = np.full(U.shape, a.t0)
            f["C"] = np.full(U.shape, C_wall)
            f["Uout"] = np.zeros(U.shape)
        win = S["window"]
        U, V = win["UV"]
        glass = np.zeros(U.shape, bool)
        for x0, x1 in WINDOWS:
            glass |= (U > x0) & (U < x1) & (V > WIN_Z[0]) & (V < WIN_Z[1])
        win["glass"] = glass
        surf_out = lambda U: 1 / (1 / U - 0.13)  # U minus the inside surface film, which h already covers
        win["Uout"] = np.where(glass, surf_out(a.u_glass), surf_out(a.u_wall))
        win["C"] = np.where(glass, 2500 * 840 * 0.008, C_wall)
        hx = S["west"]
        U, V = hx["UV"]
        hx["heater"] = (U > HEATER["y0"]) & (U < HEATER["y1"]) & (V > HEATER["z0"]) & (V < HEATER["z1"])
        s.S = S
        s._radiant_shares()

    def _xyz(s, fixed, U, V):
        axis, val = fixed
        full = np.full(U.shape, val)
        return dict(x=(full, U, V), y=(U, full, V), z=(U, V, full))[axis]

    def _radiant_shares(s):
        """Share of radiant power absorbed by each surface cell: view factor from the panel (black surfaces)."""
        hx = s.S["west"]
        P = np.stack([c[hx["heater"]] for c in hx["xyz"]], 1) + [0.06, 0, 0]  # panel front face, 6 cm off the wall
        tot = 0.0
        for name, f in s.S.items():
            if name == "west":
                f["rad"] = np.zeros(f["Ts"].shape)
                continue
            Q = np.stack([c.ravel() for c in f["xyz"]], 1)
            d = Q[None, :, :] - P[:, None, :]
            r2 = (d**2).sum(-1)
            cos_p = np.clip(d[..., 0] / np.sqrt(r2), 0, None)
            cos_s = np.clip(-(d @ f["normal"]) / np.sqrt(r2), 0, None)
            f["rad"] = (cos_p * cos_s / (np.pi * r2)).sum(0).reshape(f["Ts"].shape) * s.dx**2
            tot += f["rad"].sum()
        for f in s.S.values():
            f["rad"] /= tot

    def sample(s, f, kind, X, Y, Z):
        o = s.off[kind]
        return map_coordinates(f, [X / s.dx - o[0], Y / s.dx - o[1], Z / s.dx - o[2]], order=1, mode="nearest")

    def vel(s, X, Y, Z):
        return s.sample(s.u, "u", X, Y, Z), s.sample(s.v, "v", X, Y, Z), s.sample(s.w, "w", X, Y, Z)

    def advect(s, f, kind, dt):
        X, Y, Z = s.pos[kind]
        u, v, w = s.vel(X, Y, Z)
        return s.sample(f, kind, *(np.clip(c - dt * q, 0, L) for c, q, L in zip((X, Y, Z), (u, v, w), s.L)))

    @staticmethod
    def lap(f, dx):
        p = np.pad(f, 1, mode="edge")
        return (p[2:, 1:-1, 1:-1] + p[:-2, 1:-1, 1:-1] + p[1:-1, 2:, 1:-1] + p[1:-1, :-2, 1:-1]
                + p[1:-1, 1:-1, 2:] + p[1:-1, 1:-1, :-2] - 6 * f) / dx**2

    def step(s, dt, heater_on=True):
        a, dx = s.a, s.dx
        T = s.advect(s.T, "c", dt)
        u, v, w = s.advect(s.u, "u", dt), s.advect(s.v, "v", dt), s.advect(s.w, "w", dt)
        T += dt * NU * s.lap(T, dx)
        u += dt * NU * s.lap(u, dx); v += dt * NU * s.lap(v, dx); w += dt * NU * s.lap(w, dx)
        Tm = T.mean()
        w[:, :, 1:-1] += dt * G * ((T[:, :, 1:] + T[:, :, :-1]) / 2 - Tm) / (Tm + 273.15)
        P = a.power if heater_on else 0.0
        hx = s.S["west"]
        T[0][hx["heater"]] += dt * P * (1 - a.radiant) / hx["heater"].sum() / (RHO_CP * dx**3)
        for f in s.S.values():
            Ta = T[f["cell"]]
            q = a.h * (f["Ts"] - Ta)  # W/m², surface → air
            T[f["cell"]] = Ta + dt * q / (RHO_CP * dx)
            qrad = P * a.radiant * f["rad"] / dx**2
            f["Ts"] += dt * (qrad - q - f["Uout"] * (f["Ts"] - a.tout)) / f["C"]
        u[0] = u[-1] = 0; v[:, 0] = v[:, -1] = 0; w[:, :, 0] = w[:, :, -1] = 0
        for _ in range(3 if s.solid.any() else 1):  # shortcut: alternating projection, furniture slightly leaky
            u[s.block_u] = 0; v[s.block_v] = 0; w[s.block_w] = 0
            div = (np.diff(u, axis=0) + np.diff(v, axis=1) + np.diff(w, axis=2)) / dx
            ph = dctn(div, type=2, norm="ortho") / s.eig
            ph[0, 0, 0] = 0
            p = idctn(ph, type=2, norm="ortho")
            u[1:-1] -= np.diff(p, axis=0) / dx; v[:, 1:-1] -= np.diff(p, axis=1) / dx; w[:, :, 1:-1] -= np.diff(p, axis=2) / dx
        u[s.block_u] = 0; v[s.block_v] = 0; w[s.block_w] = 0
        s.T, s.u, s.v, s.w = T, u, v, w


SOLID = {"bed", "wardrobe", "dresser", "kallax", "shelf", "piano", "nightstand", "armchair", "bench"}


def boxes_of(path):
    """Solid furniture boxes (m) from a room.html export; rot handled as an axis-aligned bound."""
    out = {}
    for it in json.loads(Path(path).read_text())["current"]:
        if it["type"] not in SOLID:
            continue
        r = np.radians(it["rot"])
        hx = (abs(np.cos(r)) * it["w"] + abs(np.sin(r)) * it["d"]) / 200
        hy = (abs(np.sin(r)) * it["w"] + abs(np.cos(r)) * it["d"]) / 200
        x, y, z = it["x"] / 100, it["y"] / 100, it.get("z", 0) / 100
        box = (x - hx, x + hx, y - hy, y + hy, z, z + it["h"] / 100)
        out.setdefault(it["type"], []).append(box)
        if it["type"] == "kallax":
            out["kallax_plates"] = kallax_plates(box, along_x=hx > hy)
    return out


def kallax_plates(box, along_x, n=4, t=0.1):
    """KALLAX has no back: 5 shelves and 5 dividers of one cell, cubes open through the depth."""
    x0, x1, y0, y1, z0, z1 = box
    plates = [(x0, x1, y0, y1, z, z + t) for z in np.linspace(z0, z1 - t, n + 1)]
    if along_x:
        plates += [(x, x + t, y0, y1, z0, z1) for x in np.linspace(x0, x1 - t, n + 1)]
    else:
        plates += [(x0, x1, y, y + t, z0, z1) for y in np.linspace(y0, y1 - t, n + 1)]
    return plates


def run(a, path):
    furn = boxes_of(path)
    r = Room(a, [b for k, bs in furn.items() if k != "kallax" for b in bs])
    bed, dr = furn["bed"][0], furn["dresser"][0]
    probes = {"bed": r.cells((*bed[:4], 0.45, 0.75)), "dresser": r.cells((*dr[:4], dr[5], dr[5] + 0.2))}
    if "nightstand" in furn:
        ns = furn["nightstand"][0]
        probes["nightstand"] = r.cells((*ns[:4], ns[5], ns[5] + 0.2))
    t0 = time.time()
    steps = int(a.minutes * 60 / a.dt)
    series, frames = [], []
    for n in range(steps + 1):
        if n % int(60 / a.dt) == 0:
            series.append((n * a.dt / 60, *(float(r.T[c].mean()) for c in probes.values())))
        if n % int(120 / a.dt) == 0:
            frames.append(r.T.astype(np.float32).copy())
            print(f"{Path(path).stem}: {series[-1][0]:4.0f} min  bed {series[-1][1]:.2f}  dresser {series[-1][2]:.2f}"
                  + (f"  nightstand {series[-1][3]:.2f}" if len(series[-1]) > 3 else "") + f"  ({time.time() - t0:.0f} s)", flush=True)
        if n == steps:
            break
        r.step(a.dt)
        assert np.isfinite(r.T).all(), "simulation blew up; lower --dt"
    return dict(name=Path(path).stem, furn=furn, probes=probes, series=np.array(series), frames=frames,
                solid=r.solid, L=r.L, dx=r.dx)


def box_edges(ax, b, **kw):
    x0, x1, y0, y1, z0, z1 = b
    for (xa, ya, za), (xb, yb, zb) in [((x0, y0, z0), (x1, y0, z0)), ((x0, y1, z0), (x1, y1, z0)), ((x0, y0, z1), (x1, y0, z1)),
                                       ((x0, y1, z1), (x1, y1, z1)), ((x0, y0, z0), (x0, y1, z0)), ((x1, y0, z0), (x1, y1, z0)),
                                       ((x0, y0, z1), (x0, y1, z1)), ((x1, y0, z1), (x1, y1, z1)), ((x0, y0, z0), (x0, y0, z1)),
                                       ((x1, y0, z0), (x1, y0, z1)), ((x0, y1, z0), (x0, y1, z1)), ((x1, y1, z0), (x1, y1, z1))]:
        ax.plot([xa, xb], [ya, yb], [za, zb], **kw)


def plots(res, a, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter

    title = f"{a.power:.0f} W heater, {a.radiant:.0%} radiant, start {a.t0:.0f} °C, outdoor {a.tout:.0f} °C"
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    for r, c in zip(res, ["tab:blue", "tab:orange", "tab:green"]):
        t, bed, dr = r["series"].T[:3]
        if r["series"].shape[1] > 3:
            ax.plot(t, r["series"][:, 3], c=c, ls=":", lw=2, label=f"{r['name']}: nightstand top (sensor)")
        ax.plot(t, bed, c=c, lw=2, label=f"{r['name']}: bed (0.45–0.75 m)")
        ax.plot(t, dr, c=c, ls="--", label=f"{r['name']}: dresser top (thermostat)")
    ax.set_xlabel("minutes after switch-on"); ax.set_ylabel("air °C"); ax.set_title(title); ax.legend(); ax.grid(alpha=.3)
    fig.savefig(out / "probes.png", dpi=120)
    plt.close(fig)

    lo, hi = a.t0, max(float(np.percentile(f, 99.5)) for r in res for f in r["frames"])
    fig = plt.figure(figsize=(7 * len(res), 12))
    axes = [(fig.add_subplot(2, len(res), i + 1, projection="3d"), fig.add_subplot(2, len(res), len(res) + i + 1))
            for i in range(len(res))]
    def draw(n):
        for r, (a3, a2) in zip(res, axes):
            T, L, dx = r["frames"][n], r["L"], r["dx"]
            a3.cla(); a2.cla()
            idx = np.argwhere(~r["solid"])[::2]
            c = T[tuple(idx.T)]
            warm = (c - lo) / (hi - lo + 1e-9)
            a3.scatter(*((idx + .5) * dx).T, c=c, cmap="inferno", vmin=lo, vmax=hi, s=4 + 30 * warm.clip(0, 1),
                       alpha=0.08 + 0.6 * warm.clip(0, 1), linewidths=0)
            for kind, bs in r["furn"].items():
                if kind == "kallax_plates":
                    continue
                for b in bs:
                    box_edges(a3, b, c="lime" if kind in ("bed", "dresser") else "0.6", lw=1.5 if kind in ("bed", "dresser") else .7)
            box_edges(a3, (0, 0.02, HEATER["y0"], HEATER["y1"], HEATER["z0"], HEATER["z1"]), c="cyan", lw=2)
            a3.set_xlim(0, L[0]); a3.set_ylim(0, L[1]); a3.set_zlim(0, L[2]); a3.set_box_aspect(L / L.max()); a3.view_init(25, -60)
            a3.set_title(f"{r['name']} – {n * 2} min")
            k = int(0.6 / dx)
            im = a2.imshow(np.where(r["solid"][:, :, k], np.nan, T[:, :, k]).T, origin="lower", extent=[0, L[0], 0, L[1]],
                           vmin=lo, vmax=hi, cmap="inferno")
            for kind in ("bed", "dresser"):
                x0, x1, y0, y1, *_ = r["furn"][kind][0]
                a2.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec="lime", lw=2))
                a2.text((x0 + x1) / 2, (y0 + y1) / 2, kind, c="lime", ha="center", va="center")
            a2.plot([0.03, 0.03], [HEATER["y0"], HEATER["y1"]], c="cyan", lw=5)
            a2.set_title("plan at 0.6 m · heater cyan · window top")
        return []
    if not hasattr(fig, "_cb"):
        fig._cb = fig.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(lo, hi), cmap="inferno"), ax=[x for p in axes for x in p],
                               label="air °C", shrink=.6)
    fig.suptitle(title)
    FuncAnimation(fig, draw, frames=len(res[0]["frames"])).save(out / "warmup.gif", writer=PillowWriter(fps=6))
    draw(len(res[0]["frames"]) - 1)
    fig.savefig(out / "warmup_final.png", dpi=90)
    plt.close(fig)


def viewer(res, a, out):
    """Interactive three.js viewer: tools/heat_view.html with the frames embedded as uint8 base64."""
    lo, hi = a.t0, max(float(np.percentile(f, 99.5)) for r in res for f in r["frames"])
    L = res[0]["L"]
    data = dict(n=list(res[0]["solid"].shape), dx=res[0]["dx"], L=[float(v) for v in L], lo=lo, hi=hi,
                frameMinutes=[2 * i for i in range(len(res[0]["frames"]))],
                heater=[0, 0.03, HEATER["y0"], HEATER["y1"], HEATER["z0"], HEATER["z1"]],
                windows=[[x0, x1, L[1] - 0.03, L[1], *WIN_Z] for x0, x1 in WINDOWS], door=[1.13, 2.43, 0, 0.03, 0, 2.21],
                layouts=[])
    for r in res:
        air = ~r["solid"].ravel()
        q = np.stack([f.ravel()[air] for f in r["frames"]])
        q = np.round(np.clip((q - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8)
        data["layouts"].append(dict(
            name=r["name"], air=base64.b64encode(air.astype(np.uint8).tobytes()).decode(),
            frames=base64.b64encode(q.tobytes()).decode(), series=np.round(r["series"], 3).tolist(),
            furn={k: [[float(v) for v in b] for b in bs] for k, bs in r["furn"].items() if k != "kallax_plates"}))
    html = (Path(__file__).parent / "heat_view.html").read_text().replace("/*DATA*/null", json.dumps(data))
    (out / "view.html").write_text(html)


def main():
    a = args_()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor() as ex:
        res = list(ex.map(run, [a] * len(a.layouts), a.layouts))
    plots(res, a, out)
    viewer(res, a, out)
    summary = {}
    for r in res:
        t, bed, dr = r["series"].T[:3]
        reach = lambda s, d: next((float(m) for m, v in zip(t, s) if v >= a.t0 + d), None)
        summary[r["name"]] = {"bed_end": round(float(bed[-1]), 2), "dresser_end": round(float(dr[-1]), 2),
                              **{f"bed_+{d}K_min": reach(bed, d) for d in (1, 2, 3)},
                              **{f"dresser_+{d}K_min": reach(dr, d) for d in (1, 2, 3)}}
    (out / "summary.json").write_text(json.dumps(dict(args=vars(a), layouts=summary), indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
