"""Draw nepal_quake/static/nepal_offline.png: an offline basemap in Web Mercator (the projection Leaflet uses),
so it can be placed with L.imageOverlay at exact latitude/longitude bounds.

Data: Natural Earth countries (public domain), via the npm package world-atlas@2.0.2 (countries-10m.json, ISC).
    npm pack world-atlas@2.0.2 && tar xzf world-atlas-2.0.2.tgz
    python tools/make_offline_map.py package/countries-10m.json nepal_quake/static/nepal_offline.png
City and peak positions are well-known public coordinates (rounded to 0.01 degree).
"""
import json
import math
import sys

from PIL import Image, ImageDraw, ImageFont

WEST, EAST, SOUTH, NORTH = 76.0, 92.0, 22.0, 34.0      # image bounds in degrees (also used in webmap.py)
PX_PER_DEG = 160                                        # width = 2560 px
SS = 2                                                  # supersampling for smooth edges
W = int((EAST - WEST) * PX_PER_DEG)


def merc(lat):
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


Y_TOP, Y_BOT = merc(NORTH), merc(SOUTH)
H = int(round(W * (Y_TOP - Y_BOT) / math.radians(EAST - WEST)))


def to_px(lon, lat, k=1):
    x = (lon - WEST) / (EAST - WEST) * W * k
    y = (Y_TOP - merc(lat)) / (Y_TOP - Y_BOT) * H * k
    return x, y


def decode(topo):
    sc, tr = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x += dx; y += dy
            pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
        arcs.append(pts)

    def ring(idx):
        out = []
        for i in idx:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(pts if not out else pts[1:])
        return out

    res = {}
    for g in topo["objects"]["countries"]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        res[g["properties"]["name"]] = [[ring(r) for r in poly] for poly in polys]
    return res


def font(size):
    for f in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main(src, dst):
    countries = decode(json.load(open(src)))
    img = Image.new("RGB", (W * SS, H * SS), "#cfe3f1")                      # sea
    d = ImageDraw.Draw(img)
    k = SS
    for name, polys in countries.items():
        fill = "#e9e1c6" if name == "Nepal" else "#f4f1e8"
        for poly in polys:
            for i, r in enumerate(poly):
                d.polygon([to_px(lo, la, k) for lo, la in r], fill=fill if i == 0 else "#cfe3f1")
    for name, polys in countries.items():
        nep = name == "Nepal"
        for poly in polys:
            for r in poly:
                pts = [to_px(lo, la, k) for lo, la in r]
                d.line(pts + pts[:1], fill="#a3281f" if nep else "#9a9a9a", width=(3 if nep else 2) * k, joint="curve")
    # graticule: faint every 1 degree, labelled every 2
    f_s = font(15 * SS)
    for lon in range(int(WEST), int(EAST) + 1):
        x, _ = to_px(lon, SOUTH, k)
        d.line([(x, 0), (x, H * k)], fill="#b9cbd8" if lon % 2 else "#a6bccb", width=k)
        if lon % 2 == 0:
            d.text((x + 4 * k, H * k - 22 * k), f"{lon}°E", fill="#5b7384", font=f_s)
    for lat in range(int(SOUTH), int(NORTH) + 1):
        _, y = to_px(WEST, lat, k)
        d.line([(0, y), (W * k, y)], fill="#b9cbd8" if lat % 2 else "#a6bccb", width=k)
        if lat % 2 == 0:
            d.text((4 * k, y + 3 * k), f"{lat}°N", fill="#5b7384", font=f_s)
    # labels
    def label(lon, lat, text, size, color, bold=False, dot=False):
        x, y = to_px(lon, lat, k)
        ft = font(size * SS)
        if dot:
            d.ellipse([x - 4 * k, y - 4 * k, x + 4 * k, y + 4 * k], fill="#222", outline="white", width=k)
            x += 8 * k; y -= 9 * k
        else:
            bb = d.textbbox((0, 0), text, font=ft); x -= (bb[2] - bb[0]) / 2
        d.text((x, y), text, fill=color, font=ft, stroke_width=k, stroke_fill="#ffffffc0")
    label(82.5, 29.05, "NEPAL", 30, "#a3281f")
    label(85.0, 25.0, "INDIA", 24, "#8a8a8a"); label(80.3, 26.4, "INDIA", 24, "#8a8a8a")
    label(84.5, 31.6, "CHINA (TIBET)", 24, "#8a8a8a"); label(90.3, 27.1, "BHUTAN", 15, "#8a8a8a")
    for lon, lat, text in ((85.32, 27.72, "Kathmandu"), (83.99, 28.21, "Pokhara"), (87.28, 26.45, "Biratnagar"),
                           (81.62, 28.05, "Nepalgunj"), (85.14, 25.61, "Patna"), (91.14, 29.65, "Lhasa")):
        label(lon, lat, text, 14, "#222", dot=True)
    x, y = to_px(86.93, 27.99, k)
    d.polygon([(x, y - 9 * k), (x - 8 * k, y + 6 * k), (x + 8 * k, y + 6 * k)], fill="#a3281f", outline="white")
    d.text((x + 11 * k, y - 10 * k), "Mt Everest", fill="#a3281f", font=font(14 * SS), stroke_width=k, stroke_fill="#ffffffc0")
    d.text((44 * k, 8 * k), "Offline basemap: Natural Earth (public domain). Web Mercator, aligned to 76-92°E, 22-34°N.",
           fill="#5b7384", font=font(13 * SS))
    img = img.resize((W, H), Image.LANCZOS)
    img.save(dst, optimize=True)
    print(dst, img.size, f"bounds S{SOUTH} W{WEST} N{NORTH} E{EAST}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
