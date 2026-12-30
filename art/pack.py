"""python pack.py <renders> : cut, clean and shrink the pictures for the cards, and write places.js.

<renders> holds full/ (block.py), road/ (riders.py) and lab/ (lab.py), as render.sh makes them."""

import glob
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance

SOURCE = Path(sys.argv[1])
FRONTEND = Path(__file__).resolve().parent.parent / "custom_components" / "pace_rider" / "frontend"
OUT = FRONTEND / "pictures"
LIGHTS = ("day", "dusk", "night")
ROAD, ROOM = ("ahead", "behind", "pace", "grey"), ("rider", "champion")


def clean(im, feather, cut):
    """Remove what the shadow catcher leaves where there is no shadow, and soften the edges of the frame."""
    a = np.array(im.convert("RGBA")).astype(float)
    k = np.clip((a[..., 3] - cut) * 255 / (255 - cut), 0, 255)
    if feather:
        h, w = k.shape
        y, x = np.mgrid[0:h, 0:w]
        k = k * np.clip(np.minimum.reduce([x, w - 1 - x, y, h - 1 - y]) / feather, 0, 1)
    a[..., 3] = k
    return Image.fromarray(a.astype("uint8"), "RGBA")


def grey_walls(im):
    """At night the outside of the walls is too blue. Warm parts stay."""
    a = np.array(im.convert("RGBA")).astype(float)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    y = 0.3 * r + 0.59 * g + 0.11 * b
    t = np.clip((b - r) / 40, 0, 1)[..., None] * 0.55
    a[..., :3] = a[..., :3] * (1 - t) + (y[..., None] * np.array([0.93, 0.98, 1.12])) * t
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8"), "RGBA")


def save(im, name, quality):
    im.save(OUT / f"{name}.avif", quality=quality, speed=4)


def sheet(pattern, columns, count, name, change):
    """Put the frames of one movement into one picture. Returns the size of a frame."""
    files = sorted(glob.glob(str(SOURCE / pattern)))
    assert len(files) == count, (name, len(files), count)
    frames = [change(Image.open(f)) for f in files]
    w, h = frames[0].size
    whole = Image.new("RGBA", (w * columns, h * (count // columns)))
    for i, frame in enumerate(frames):
        whole.paste(frame, (i % columns * w, i // columns * h))
    save(whole, name, 65)
    return [w, h]


def single(folder, name, light, out):
    im = Image.open(SOURCE / folder / f"{name}-{light}.png").convert("RGBA")
    if name in ("treeA", "treeB", "post"):
        im = clean(im, 10, 7)
    if light == "night":
        if name == "room":
            im = grey_walls(im)
        elif folder == "full" and name != "water":
            im = ImageEnhance.Color(im).enhance(0.6)
    save(im, f"{out}-{light}", 75)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    places = json.loads((SOURCE / "full" / "places.json").read_text())
    rider = json.loads((SOURCE / "road" / "rider.json").read_text())
    room = json.loads((SOURCE / "lab" / "lab.json").read_text())
    cells = {}
    with ThreadPoolExecutor(5) as pool:
        jobs = []
        for light in LIGHTS:
            day = light == "day"
            for n in ("block", "water", "treeA", "treeB", "post"):
                jobs.append(pool.submit(single, "full", n, light, n))
            for n in ("room", "tubes"):
                jobs.append(pool.submit(single, "lab", n, light, f"lab-{n}"))
            for n in ROAD:
                cells["road"] = pool.submit(
                    sheet,
                    f"road/r-{n}-{light}-??.png",
                    8,
                    32,
                    f"r-{n}-{light}",
                    lambda i, c=8 if day else 14: clean(i, 16, c),
                )
                jobs.append(cells["road"])
            for n in ROOM:
                cells["rider"] = pool.submit(
                    sheet,
                    f"lab/{n}-{light}-??.png",
                    8,
                    32,
                    f"lab-{n}-{light}",
                    lambda i, c=12 if day else 16: clean(i, 24, c),
                )
                jobs.append(cells["rider"])
            cells["medal"] = pool.submit(
                sheet, f"lab/medal-{light}-??.png", 4, 16, f"lab-medal-{light}", lambda i: i.convert("RGBA")
            )
            jobs.append(cells["medal"])
        for job in jobs:
            job.result()
    places["rider"] = {**rider, "cell": cells["road"].result()}
    room["cells"] = {
        "rider": cells["rider"].result(),
        "champion": cells["rider"].result(),
        "medal": cells["medal"].result(),
    }
    room["crops"].pop("mask", None)
    digest = hashlib.sha256()
    for path in sorted(OUT.glob("*.avif")):
        digest.update(path.name.encode() + path.read_bytes())
    (FRONTEND / "places.js").write_text(
        "// Made by art/pack.py: where things are in the pictures, as shares of their width and height.\n"
        f'export const PICTURES = "{digest.hexdigest()[:8]}"; // Changes when a picture does.\n'
        f"export const ROAD = {json.dumps(places)};\nexport const ROOM = {json.dumps(room)};\n"
    )
    for light in LIGHTS:
        print(light, sum(p.stat().st_size for p in OUT.glob(f"*-{light}.avif")) // 1024, "KB")


if __name__ == "__main__":
    main()
