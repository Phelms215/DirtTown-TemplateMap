#!/usr/bin/env python3
"""Checks the map file without the game: python3 check.py [map.toml] [--picture preview.png]
It builds the ground from the rows the way the game's texts describe them, at 0.25 m, and holds it against the "# place:" and "# plot:" lines."""
import math, os, re, struct, sys, tomllib, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# The materials of Dirt Town 0.2.0 (8bc760ee0dcf), with their colours, from its materials.toml. A map holds 16 at most.
BASE = {"sand": (224, 199, 130), "gravel": (143, 143, 140), "clay": (176, 104, 72), "asphalt": (70, 70, 74), "ice": (196, 226, 247), "snow": (240, 243, 250),
        "rock": (122, 116, 108), "concrete": (178, 178, 172), "duff": (74, 54, 38), "topsoil": (94, 66, 44), "moraine": (115, 97, 74), "dirt": (150, 108, 78),
        "quartz": (236, 226, 240), "quartz_gravel": (208, 200, 214), "rusty_ore": (190, 72, 34), "blue_ore_2": (56, 102, 173), "rusty_ore_2": (190, 72, 34)}
MOST, LAYERS = 16, 4                                                # materials in a map, layers in one spot
MACHINES = {"excavator", "dozer", "large_loader", "hauler", "truck", "compactor", "hooklift", "dirtbike", "bandvagn", "snowmobile", "feeder"}
TOOLS = {"forward_station", "bucket", "large_bucket", "excavator_bucket", "planing_bucket", "rock_bucket", "breaker", "rock_claw", "tiltrotator", "wheeled_crusher",
         "screener", "trailer", "bale_trailer", "forks", "pipe", "pipe_small", "loader_planing_bucket", "loader_rock_bucket"}
SPECIES = {"pine", "birch", "oak"}
PLANTS = {"grass", "hay", "heath", "scrub", "flowers", "lawn", "ditch"}
ROWS = {"site_rect", "site_set", "field_move", "paint", "flatten", "spread", "vegetation", "water_level", "tree", "road", "spawn", "attachment", "machine"}
CELL = .25


class Map:
    def __init__(self, file):
        self.text = open(file, encoding="utf-8").read(); self.d = tomllib.loads(self.text)
        self.rows, self.bad, self.good = self.d["recipe"], [], []
        self.places = []                                           # sort, name, x0, x1, z0, z1
        n = r"(-?[\d.]+)"
        for m in re.finditer(rf"^\s*# (place|plot): (.+?), x {n}\.\.{n}, z {n}\.\.{n}\s*$", self.text, re.M): self.places.append((m[1], m[2], *map(float, m.groups()[2:])))
        said = len(re.findall(r"^\s*# (?:place|plot): ", self.text, re.M))
        self.Check(said == len(self.places), f"{said} place and plot lines read")

    def Check(self, ok, what): (self.good if ok else self.bad).append(what); return ok
    def Rows(self, tool): return [r for r in self.rows if r["tool"] == tool]

    def Build(self):
        r = self.Rows("site_rect")[0]["rect"]; self.x0, self.z0, self.x1, self.z1 = r
        self.X, self.Z = np.meshgrid(np.arange(self.x0 + CELL / 2, self.x1, CELL), np.arange(self.z0 + CELL / 2, self.z1, CELL))
        self.names = self.d["site"]["materials"]; s = self.Rows("site_set")[0]
        self.high = self.Field(True); self.straight = self.Field(False)
        # layers from the top down: material and thickness, of each spot
        self.mat = np.full((8, *self.X.shape), -1); self.thick = np.zeros((8, *self.X.shape))
        for i, (m, t) in enumerate(zip(reversed(s["materials"]), reversed(s["thicknesses"]))): self.mat[i] = self.names.index(m); self.thick[i] = t
        self.water = np.zeros_like(self.X); self.grass = np.zeros_like(self.X, bool); self.road = np.zeros_like(self.X, bool)
        for r in self.rows:
            t = r["tool"]
            if t == "paint": w = self.Disc(r) > .5; self.Take(w * r["thickness"]); self.Lay(r["material"], w * r["thickness"])
            if t == "flatten":
                w = self.Disc(r) * r.get("weight", 1); by = w * (r["height"] - self.high); self.Take(np.maximum(-by, 0)); self.thick[0] += np.maximum(by, 0); self.high += by; self.straight += by
            if t == "spread": by = self.Disc(r) * r["thickness"]; self.Lay(r["material"], by); self.high += by; self.straight += by
            if t == "water_level": self.water = np.maximum(self.water, np.where(self.Disc({**r, "hardness": 1, "points": [[r["x"], r["z"], 0]]}) > .5, np.maximum(r["height"] - self.high, 0), 0))
            if t == "vegetation": self.grass |= self.Disc(r) > .5
            if t == "road":
                for a, b in zip(r["points"], r["points"][1:]): self.road |= self.Along(a, b) <= r["width"] / 2

    def Field(self, smooth):                                        # smooth: a cubic B-spline, as such a net is rounded; else straight between the points
        f = self.d["field"]; s = f["spacing"]; by = {}
        for r in self.Rows("field_move"):
            for a, b in zip(r["at"], r["by"]): by[tuple(a)] = by.get(tuple(a), 0) + b[1]
        nx, nz = int((self.x1 - self.x0) // s) + 6, int((self.z1 - self.z0) // s) + 6; h = np.zeros((nz, nx))
        for (x, z), y in by.items(): h[int((z - self.z0) // s) + 2, int((x - self.x0) // s) + 2] = y
        h[1] = h[0] = h[2]; h[:, 1] = h[:, 0] = h[:, 2]
        def Weigh(v):
            i = np.floor(v).astype(int); t = v - i
            w = [(1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t ** 2 + 4) / 6, (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6, t ** 3 / 6] if smooth else [0 * t, 1 - t, t, 0 * t]
            return i, w
        ix, wx = Weigh((self.X - self.x0) / s); iz, wz = Weigh((self.Z - self.z0) / s); out = np.full(self.X.shape, float(f["height"]))
        for a in range(4):
            for b in range(4): out += wz[a] * wx[b] * h[iz + a + 1, ix + b + 1]
        return out

    def Along(self, a, b):
        dx, dz = b[0] - a[0], b[1] - a[1]; l = dx * dx + dz * dz; t = np.clip(((self.X - a[0]) * dx + (self.Z - a[1]) * dz) / l, 0, 1) if l else 0
        return np.hypot(self.X - a[0] - t * dx, self.Z - a[1] - t * dz)

    def Disc(self, r):                                              # a stroke is a disc at each of its points; hardness is where the edge begins to fade
        d = np.min([np.hypot(self.X - p[0], self.Z - p[1]) for p in r["points"]], axis=0) / r["radius"]; h = min(r["hardness"], .9999)
        t = np.clip((1 - d) / (1 - h), 0, 1); return t * t * (3 - 2 * t)

    def Take(self, depth):
        for i in range(8): cut = np.minimum(self.thick[i], depth); self.thick[i] -= cut; depth = depth - cut
        self.Close()

    def Lay(self, material, thick):
        on = thick > .001; m = self.names.index(material); same = on & (self.mat[0] == m); self.thick[0] += np.where(same, thick, 0); new = on & ~same
        self.mat = np.where(new, np.concatenate([np.full((1, *self.X.shape), m), self.mat[:-1]]), self.mat); self.thick = np.where(new, np.concatenate([thick[None], self.thick[:-1]]), self.thick); self.Close()

    def Close(self):
        order = np.argsort(self.thick <= .001, axis=0, kind="stable"); self.mat = np.take_along_axis(self.mat, order, 0); self.thick = np.take_along_axis(self.thick, order, 0)
        self.mat = np.where(self.thick <= .001, -1, self.mat)

    def In(self, x0, x1, z0, z1): return (self.X > x0) & (self.X < x1) & (self.Z > z0) & (self.Z < z1)
    def Place(self, name): return next(p[2:] for p in self.places if p[1] == name)
    def At(self, a, x, z): return a[..., int((z - self.z0) / CELL), int((x - self.x0) / CELL)]


def Spots(r):                                                      # every x, z a row names
    if "points" in r: yield from ((p[0], p[1]) for p in r["points"])
    if r["tool"] == "field_move": yield from r["at"]
    elif "x" in r: yield r["x"], r["z"]


def Run(m):
    C, d, rows = m.Check, m.d, m.rows; mats = d["site"]["materials"]; r = m.Rows("site_rect")[0]["rect"]
    C(re.search(r"^recipe = \[$", m.text, re.M), "recipe opens on a line of its own, as the game's editor wants it")
    C(all(x["tool"] in ROWS for x in rows), f"{len(rows)} rows, all of a kind this check knows")
    C(all(v % 8 == 0 for v in r), f"the map is {r[2] - r[0]} x {r[3] - r[1]} m, in steps of 8 m")
    lost = [x for x in mats if x not in BASE]; C(not lost, f"every material is the game's own {lost or ''}")
    C(len(mats) <= MOST and len(set(mats)) == len(mats), f"{len(mats)} materials, {MOST} at most, none twice")
    used = {x["material"] for x in rows if "material" in x} | {l["material"] for l in d["site"]["layers"]}; C(used <= set(mats), "every material a row lays is in the list")
    s = m.Rows("site_set")[0]; l = d["site"]["layers"]
    C(s["materials"] == [x["material"] for x in l] and s["thicknesses"] == [x["thickness"] for x in l] and s["densities"] == [x["density"] for x in l], "the layers row and [site] layers say the same")
    C(math.isclose(sum(s["thicknesses"]), d["field"]["height"]), f"layers are {sum(s['thicknesses'])} m, as high as the field")
    said = {x["name"] for x in m.Rows("machine")}; put = [x["machine"] for x in m.Rows("spawn") if x["machine"] != "avatar"]; tools = {x["name"] for x in m.Rows("attachment")}
    C(said <= MACHINES and tools <= TOOLS, f"every machine and tool is the game's own: {', '.join(sorted(said | tools))}")
    C(set(put) <= said | tools and len(put) == len(set(put)), "everything put down is said first, once")
    C("forward_station" in tools, "there is a station")
    C(all(x["species"] in SPECIES for x in m.Rows("tree")) and all(set(x["kinds"]) <= PLANTS for x in m.Rows("vegetation")), f"{len(m.Rows('tree'))} trees and the grass are kinds the game has")
    off = [(x["tool"], p) for x in rows for p in Spots(x) if not (r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3])] + [("sign", p["center"]) for p in d["prop"] if not (r[0] < p["center"][0] < r[2] and r[1] < p["center"][1] < r[3])]
    C(not off, f"every position lies on the map {off or ''}")
    C(all(len(x["at"]) == len(x["by"]) and all(v % d["field"]["spacing"] == 0 for p in x["at"] for v in p) for x in m.Rows("field_move")), "every lifted point is one of the net")
    C(all(re.fullmatch(r"[A-Z0-9'., \n]+", p["text"]) and max(map(len, p["text"].split("\n"))) <= 15 for p in d["prop"]), f"{len(d['prop'])} signs, with letters a sign has, 15 to a line at most")
    me = m.Rows("spawn")[0]; C([me["x"], me["z"]] == d["avatar"]["position"] and me["yaw_deg"] == d["avatar"]["yaw"], "[avatar] and the avatar row say the same")

    m.Build(); P = m.places; H = d["field"]["height"]
    both = [(a[1], b[1]) for i, a in enumerate(P) for b in P[i + 1:] if a[2] < b[3] and b[2] < a[3] and a[4] < b[5] and b[4] < a[5]]
    C(not both, f"none of the {len(P)} places and plots overlap {both or ''}")
    C(all(r[0] <= p[2] < p[3] <= r[2] and r[1] <= p[4] < p[5] <= r[3] for p in P), "all of them lie on the map")
    for sort, name, *b in P:
        if sort == "plot":
            i = m.In(*b); flat = max(np.abs(m.high[i] - H).max(), np.abs(m.straight[i] - H).max()); top = {m.names[k] for k in np.unique(m.mat[0][i])}
            C(flat < .001 and top == {s["materials"][-1]} and not (m.water[i] > 0).any() and not m.grass[i].any(), f"plot '{name}' is {b[1] - b[0]:g} x {b[3] - b[2]:g} m, level at {H} m and empty")
    row = [x for x in rows if x.get("group") == "Materials"]; box = m.Place("materials"); seen = []
    for x in row:
        i = m.Disc(x) > .5; w = m.In(*box); k = m.names.index(x["material"])
        if C((m.mat[0][i] == k).all() and not (i & ~w).any() and np.allclose(m.high[i], H), f"strip of {x['material']}: x {m.X[i].min() - CELL / 2:g}..{m.X[i].max() + CELL / 2:g}, {m.thick[0][i].min():g} m deep or more"): seen.append(x["material"])
    C(sorted(seen) == sorted(mats), f"all {len(mats)} materials of the map have a strip")
    gap = [min(np.hypot(p[0] - q[0], p[1] - q[1]) for p in a["points"] for q in b["points"]) - a["radius"] - b["radius"] for i, a in enumerate(row) for b in row[i + 1:]]
    C(min(gap) > 1, f"the strips lie {min(gap):g} m apart or more")
    C(((m.mat >= 0).sum(0) <= LAYERS).all(), f"no spot has more than {LAYERS} layers, the most is {(m.mat >= 0).sum(0).max()}")
    x, z, w, _ = (m.Place("layers")[0] + m.Place("layers")[1]) / 2, (m.Place("layers")[2] + m.Place("layers")[3]) / 2, 0, 0
    tops = [m.names[m.At(m.mat, x + o, z)[0]] for o in (15, 10.25, 6.75, 2)]; C(tops == ["topsoil", "gravel", "clay", "dirt"], f"from the rim to the bottom of the pit you walk on {', '.join(tops)}")
    for name, want in (("gentle slope", (4, 7)), ("hill top", (0, 2)), ("steep side", (25, 50))):
        b = m.Place(name); deg = []
        for h in (m.high, m.straight): j = m.In(b[0], b[1], b[2], b[3]); deg.append(np.degrees(np.arctan(np.abs(np.gradient(h, CELL, axis=1)[j]))).max())
        C(all(want[0] <= g <= want[1] for g in deg), f"{name}: {deg[0]:.0f} degrees at most when the net is rounded, {deg[1]:.0f} when it is not")
    b = m.Place("pond"); wet = m.water > 0; C(wet.any() and not (wet & ~m.In(*b)).any(), f"the pond holds {m.water.sum() * CELL ** 2:.0f} m3, {m.water.max():.1f} m deep at most, inside its place")
    C(all(x["height"] < H for x in m.Rows("water_level")), "the water stands lower than the flat ground")
    clay = m.names.index("clay"); C((m.mat[0][wet] == clay).all(), "there is clay under all of the water")
    C(m.In(*m.Place("road"))[m.road].all() and all(abs(m.high[m.road] - H) < .001), "the road is where it says, on level ground")
    poles = [(28 + 40 * i, 110) for i in range(6)]; b = m.Place("pole line"); C(all(b[0] < p[0] < b[1] and b[2] < p[1] < b[3] for p in poles), "five spans of 40 m fit on the pole line")
    b = m.Place("trench 60 m"); C(b[1] - b[0] >= 60, "60 m of trench fit"); b = m.Place("slab 10 x 10"); C(min(b[1] - b[0], b[3] - b[2]) >= 10, "a slab of 10 x 10 m fits")
    b = m.Place("yard"); stand = [(x["x"], x["z"]) for x in rows if x["tool"] in ("spawn", "attachment")]; stand = sorted(set(stand))
    C(all(b[0] + 3 < x < b[1] - 3 and b[2] + 3 < z < b[3] - 3 for x, z in stand), "you, the station and the machines stand in the yard")
    near = min(math.dist(a, c) for i, a in enumerate(stand) for c in stand[i + 1:]); C(near >= 11, f"and {near:.0f} m apart or more, middle to middle")
    trees = [(x["x"], x["z"]) for x in m.Rows("tree")]; b = m.Place("trees"); C(all(b[0] < x < b[1] and b[2] < z < b[3] for x, z in trees), "the trees are where the comment says")


def Picture(m, file, k=5):                                          # k points a metre, seen from above: x to the right, z down
    img = np.zeros((*m.X.shape, 3)); top = m.mat[0]
    for i, n in enumerate(m.names): img[top == i] = BASE.get(n, (255, 0, 255))
    grown = m.grass & (top == m.names.index(m.Rows("site_set")[0]["materials"][-1])); img[grown] = (104, 134, 66); img[m.road] = (62, 62, 66)
    gx, gz = np.gradient(m.high, CELL, axis=1), np.gradient(m.high, CELL, axis=0); img *= np.clip(1 - .75 * gx - .45 * gz, .45, 1.5)[..., None]
    img = np.where((m.water > 0)[..., None], np.array([62, 112, 160]) * (1.1 - .15 * m.water[..., None]), img)
    img = np.clip(img, 0, 255).astype(np.uint8); u = np.arange(int((m.x1 - m.x0) * k)) / k / CELL; v = np.arange(int((m.z1 - m.z0) * k)) / k / CELL
    img = img[v.astype(int)][:, u.astype(int)].copy(); T, W = img.shape[:2]
    X = lambda x: int((x - m.x0) * k); Y = lambda z: int((z - m.z0) * k)
    def Box(x0, x1, z0, z1, c, fill=False):
        a, b, e, f = max(X(x0), 0), min(X(x1), W - 1), max(Y(z0), 0), min(Y(z1), T - 1)
        if fill: img[e:f + 1, a:b + 1] = c
        else: img[e, a:b + 1] = c; img[f, a:b + 1] = c; img[e:f + 1, a] = c; img[e:f + 1, b] = c
    def Write(x, z, s, c=(255, 255, 255), z2=2):                       # middle at x, z
        w = len(s) * 4 * z2 - z2; a, t = min(max(X(x) - w // 2, 3), W - w - 3), Y(z) - 5 * z2 // 2
        img[max(t - 2, 0):t + 5 * z2 + 2, a - 2:a + w + 2] = img[max(t - 2, 0):t + 5 * z2 + 2, a - 2:a + w + 2] // 3
        for i, ch in enumerate(s.upper()):
            g = FONT.get(ch, 0)
            for q in range(15):
                if g >> (14 - q) & 1: y0, x0 = t + q // 3 * z2, a + (i * 4 + q % 3) * z2; img[y0:y0 + z2, x0:x0 + z2] = c
    for t, n, *b in m.places: Box(*b, (255, 236, 150) if t == "plot" else (225, 225, 225))
    for r in m.Rows("tree"): Box(r["x"] - 1.2, r["x"] + 1.2, r["z"] - 1.2, r["z"] + 1.2, {"pine": (30, 78, 40), "birch": (196, 206, 120), "oak": (70, 116, 40)}[r["species"]], True)
    for i in range(6): Box(27.5 + 40 * i, 28.5 + 40 * i, 109.5, 110.5, (255, 255, 255), True)
    for p in m.d["prop"]: x, z = p["center"]; Box(x - .8, x + .8, z - .3, z + .3, (255, 90, 60), True)
    for i, r in enumerate(rows_of(m)):
        c = (90, 230, 120) if r["tool"] == "spawn" and r["machine"] == "avatar" else (90, 200, 255) if r.get("name") == "forward_station" else (250, 200, 40)
        Box(r["x"] - 1.5, r["x"] + 1.5, r["z"] - 3, r["z"] + 3, c, True); Write(r["x"], r["z"] + (5 if i % 2 else -5), {"avatar": "you", "forward_station": "station"}.get(r.get("machine", r.get("name")), r.get("machine", r.get("name"))).replace("_", " "), z2=2)
    for t, n, *b in m.places:
        if n not in ("materials", "gentle slope", "steep side", "hill top", "road"): Write((b[0] + b[1]) / 2, b[2] + 2.5 if n in ("layers", "pond", "trees") else b[3] - 2.5 if n == "yard" else (b[2] + b[3]) / 2, n.replace("heap of ", ""))
    Write(165, 12, "gentle slope"); Write(198, 24, "top"); Write(214, 12, "steep"); Write(128, 96, "road")
    for i, r in enumerate(x for x in m.rows if x.get("group") == "Materials"): Write(r["points"][0][0], 55.5 + 3 * (i % 2), r["material"].replace("_", " "))
    raw = b"".join(b"\0" + l.tobytes() for l in img); chunk = lambda n, b: struct.pack(">I", len(b)) + n + b + struct.pack(">I", zlib.crc32(n + b))
    open(file, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", W, T, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def rows_of(m): return [r for r in m.rows if r["tool"] == "spawn" or r.get("name") == "forward_station"]
FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", (0b010101111101101, 0b110101110101110, 0b011100100100011, 0b110101101101110, 0b111100110100111, 0b111100110100100, 0b011100101101011,
    0b101101111101101, 0b111010010010111, 0b001001001101010, 0b101101110101101, 0b100100100100111, 0b101111111101101, 0b110101101101101, 0b010101101101010, 0b110101110100100, 0b010101101111011,
    0b110101110101101, 0b011100010001110, 0b111010010010010, 0b101101101101111, 0b101101101101010, 0b101101111111101, 0b101101010101101, 0b101101010010010, 0b111001010100111,
    0b111101101101111, 0b010110010010111, 0b110001010100111, 0b110001010001110, 0b101101111001001, 0b111100110001110, 0b011100111101111, 0b111001010010010, 0b111101111101111, 0b111101111001110)))

if __name__ == "__main__":
    a = sys.argv[1:]; picture = a.pop(a.index("--picture") + 1) if "--picture" in a else None; a = [x for x in a if x != "--picture"]
    m = Map(a[0] if a else os.path.join(HERE, "mod/sites/template_map/template_map.toml")); Run(m)
    for g in m.good: print("  ok   ", g.strip())
    for b in m.bad: print("  WRONG", b)
    print(f"{len(m.good)} right, {len(m.bad)} wrong")
    if picture: Picture(m, picture); print("wrote", picture)
    sys.exit(bool(m.bad))
