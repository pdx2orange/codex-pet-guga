"""Rebuild the V3 motion from the unmodified v1.0.1 spritesheet."""

import argparse
import hashlib
import io
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ATLAS = "gugugaga-expressions/spritesheet.webp"
BASE_SHA = "5fc35907ecd9fd3ce88117ed807832c185f9b89c00470ff88258453eceab86a7"
STATES = (
    "idle",
    "running-right",
    "running-left",
    "waving",
    "jumping",
    "failed",
    "waiting",
    "running",
    "review",
    "look-row-9",
    "look-row-10",
)


def register(im):
    """Anchor the feet and belly while keeping occluding flippers in front."""
    rows = {
        name: [
            im.crop((x, y * 208, x + 192, (y + 1) * 208))
            for x in range(0, 1536 if y >= 9 else 768, 192)
        ]
        for y, name in enumerate(STATES)
    }

    def tile(s, i):
        return np.array(rows[s][i])

    def offset(a, x=0, y=0):
        b = np.roll(a, (x, y), (1, 0))
        if x > 0:
            assert not b[:, :x, 3].any()
        if x < 0:
            assert not b[:, x:, 3].any()
        if y > 0:
            assert not b[:y, :, 3].any()
        if y < 0:
            assert not b[y:, :, 3].any()
        return b

    Y, X = np.indices((208, 192))

    def join(top, bottom, rail):
        # Choose a continuous boundary through matching opaque fur or empty space.
        # Adjacent source pixels are copied as-is, never interpolated.
        d = np.abs(top.astype(float) - bottom.astype(float))
        cost = d[:, :, :3].mean(axis=2) + 2 * d[:, :, 3]
        cost = cost + 0.3 * (np.roll(cost, 1, axis=0) + np.roll(cost, -1, axis=0))
        cost += 1.35 * (Y - rail) ** 2
        cost[np.abs(Y - rail) > 6] += 5000
        cost = cost[94:183, :]
        path = np.zeros_like(cost, dtype=int)
        track = cost[:, 0]
        for x in range(1, 192):
            opts = np.asarray([np.roll(track, h) + 3 * abs(h) for h in (-2, -1, 0, 1, 2)])
            path[:, x] = opts.argmin(axis=0) - 2
            track = cost[:, x] + opts.min(axis=0)
        y = track.argmin()
        cut = np.zeros(192, dtype=int)
        for x in range(191, -1, -1):
            cut[x] = y + 94
            y -= path[y, x]
        return np.where((Y < cut)[:, :, None], top, bottom)

    def rail(points):
        return np.interp(np.arange(192), *[list(t) for t in zip(*points)])

    rest = tile("idle", 0)
    # Fill the side exposed by lifting a flipper with the same unoccluded
    # black side from a folded-flipper pose. Lock lower torso, tail and feet.
    side = offset(tile("waiting", 1), 4)
    side[:, 128:] = tile("waiting", 1)[:, 128:]
    bare = join(
        side,
        rest,
        rail(
            [(0, 165), (53, 165), (63, 157), (77, 150), (118, 150), (131, 156), (138, 165), (191, 165)]
        ),
    )
    bare[165:] = rest[165:]
    bare[:165, :64] = side[:165, :64]
    bare[:165, 132:] = side[:165, 132:]

    def anchor(mode):
        a = rest.copy()
        if "L" in mode:
            a[:, :64] = bare[:, :64]
        if "R" in mode:
            a[:, 132:] = bare[:, 132:]
        return a

    # Registered source offsets and sleeve depth. The vertical thresholds include
    # the clasp, dropped hair and the foreground wing tips where applicable.
    spec = {
        "idle": [(0, 0, "")] * 4,
        "waving": [(1, -2, ""), (0, -2, "L"), (-2, -2, "L"), (-2, -2, "")],
        "failed": [(1, -2, ""), (0, -1, ""), (-1, -8, ""), (0, 0, "")],
        "waiting": [(1, 1, ""), (2, 1, "LR"), (6, 0, "LR"), (6, 0, "LR")],
        "running": [(0, 0, ""), (2, -1, "L"), (2, -1, "LR"), (4, -1, "R")],
        "review": [(-1, 0, "L"), (-3, -1, "L"), (12, 0, "LR"), (0, 0, "L")],
        "look-row-9": [(0, 0, "")] * 8,
        "look-row-10": [(0, 0, "")] * 8,
    }
    sleeves = {
        ("waving", 1): (132, 0),
        ("waving", 2): (134, 0),
        ("failed", 2): (0, 0),
        ("waiting", 1): (147, 147),
        ("waiting", 2): (151, 151),
        ("waiting", 3): (151, 151),
        ("running", 1): (157, 0),
        ("running", 2): (161, 161),
        ("running", 3): (0, 160),
        ("review", 0): (145, 0),
        ("review", 1): (154, 0),
        ("review", 2): (157, 153),
        ("review", 3): (148, 0),
    }
    for name, settings in spec.items():
        for i, (dx, dy, mode) in enumerate(settings):
            top = offset(tile(name, i), dx, dy)
            fixed = anchor(mode)
            l, r = sleeves.get((name, i), (0, 0))
            clip = 143 if name.startswith("look") else 139
            if (name, i) == ("failed", 2):
                clip = 146
            left = l or 118
            right = r or 118
            ltip = left if l >= 142 and name != "failed" else 125
            rtip = right if r >= 142 and name != "failed" else 125
            line = rail(
                [
                    (0, left),
                    (56, left),
                    (68, ltip),
                    (80, ltip if ltip > 128 else 127),
                    (91, ltip if ltip > 128 else clip),
                    (98, max(ltip, rtip, clip) if name == "waiting" else clip),
                    (110, max(clip, rtip)),
                    (118, max(clip - 3, rtip)),
                    (127, rtip),
                    (138, right),
                    (191, right),
                ]
            )
            if name == "review" and i == 2:
                line = rail(
                    [
                        (0, 156),
                        (62, 156),
                        (77, 136),
                        (103, 140),
                        (122, 153),
                        (134, 150),
                        (147, 144),
                        (191, 144),
                    ]
                )
            if name == "failed" and i == 2:
                line = rail(
                    [
                        (0, 163),
                        (58, 163),
                        (69, 157),
                        (84, 146),
                        (116, 146),
                        (131, 155),
                        (143, 163),
                        (191, 163),
                    ]
                )
            if not mode or name == "waving":
                line = rail(
                    [
                        (0, left),
                        (58, left),
                        (72, 115),
                        (86, 109),
                        (110, 109),
                        (126, 114),
                        (135, right),
                        (191, right),
                    ]
                )
                if name.startswith("look"):
                    d = i + (8 if name == "look-row-10" else 0)
                    top = offset(
                        tile(name, i), [1, -1, -2, -2, -2, -2, -2, -2, -2, -2, -1, -1, 0, 1, 1, 1][d], 0
                    )
                    line = rail(
                        [
                            (0, 119),
                            (50, 119),
                            (66, 145),
                            (79, 148),
                            (97, 148),
                            (116, 148),
                            (128, 146),
                            (145, 119),
                            (191, 119),
                        ]
                    )

                elif name == "waving" and mode:
                    line = rail(
                        [
                            (0, 134),
                            (61, 134),
                            (75, 115),
                            (90, 110),
                            (108, 109),
                            (130, 114),
                            (145, 118),
                            (191, 118),
                        ]
                    )
            if name == "review" and i == 1:
                line = rail(
                    [
                        (0, 145),
                        (58, 145),
                        (81, 153),
                        (92, 152),
                        (115, 141),
                        (126, 125),
                        (142, 120),
                        (191, 120),
                    ]
                )
            a = join(top, fixed, line)

            if name.startswith("look"):
                a[135:148, 67:130] = top[135:148, 67:130]
                a[148:] = rest[148:]
                if d in range(5, 14):
                    a[147:156, 87:118] = top[147:156, 87:118]
            if (name, i) == ("review", 2):
                a[153:, :54] = fixed[153:, :54]

            if (name, i) == ("running", 2):
                a[158:, 136:] = fixed[158:, 136:]
            if name == "failed" and i == 2:
                a[163:] = rest[163:]
            if "L" in mode:
                n = 161 if (name, i) == ("review", 2) else 163
                a[n:, :66] = fixed[n:, :66]
            if "R" in mode:
                a[162:, 133:] = fixed[162:, 133:]
            a[164:] = rest[164:]
            if (name, i) == ("running", 2):
                a[159:, :] = fixed[159:, :]
                a[164:] = rest[164:]
            if name == "review" and i == 1:
                a[151:, 64:79] = fixed[151:, 64:79]
            if "L" in mode:
                a[164:166, :50] = side[164:166, :50]
            if "R" in mode:
                a[164:166, 148:] = side[164:166, 148:]
            rows[name][i] = Image.fromarray(a)
    # Register side running at the near leg and preserve the forward flipper.
    # Match the chest to the contact frame and keep shoulder, tail and feet live.
    chest = tile("running-right", 0)
    for i, dx, dy in [(1, -3, -7), (2, -3, -15)]:
        step = tile("running-right", i)
        lower = np.roll(chest, (dy, dx), axis=(0, 1))
        # Select the central profile of the exposed fur, leaving zipper and paws.
        take = (X >= 105) & (X <= 127) & (Y >= 124) & (Y < 174 + dy + (X - 117) * 0.48)
        take &= (Y > 128) | (X < 125)
        take &= (lower[:, :, 3] > 175) & (step[:, :, 3] > 175)
        step[take] = lower[take]
        rows["running-right"][i] = Image.fromarray(step)
        rows["running-left"][i] = rows["running-right"][i].transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    sheet = im.copy()
    for y, name in enumerate(STATES):
        for i, image in enumerate(rows[name]):
            sheet.paste(image, (i * 192, y * 208))
    sheet.paste(rows["idle"][0], (6 * 192, 0))
    return sheet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, help="An extracted v1.0.1 spritesheet")
    parser.add_argument("--output", type=Path, help="Write a new WebP instead of comparing")
    args = parser.parse_args()
    source = (
        args.base.read_bytes()
        if args.base
        else subprocess.check_output(["git", "show", f"v1.0.1:{ATLAS}"], cwd=ROOT)
    )
    if hashlib.sha256(source).hexdigest() != BASE_SHA:
        raise SystemExit("Expected the original v1.0.1 WebP")
    original = Image.open(io.BytesIO(source)).convert("RGBA")
    registered = register(original)
    raw = subprocess.check_output(
        ["node", str(Path(__file__).with_name("motion.mjs"))],
        input=original.tobytes() + registered.tobytes(),
    )
    if len(raw) != original.width * original.height * 4:
        raise SystemExit("Incomplete sprite data")
    if args.output:
        with args.output.open("xb") as output:
            Image.frombytes("RGBA", original.size, raw).save(
                output, "WEBP", lossless=True, quality=100, method=6, exact=True
            )
        return
    packaged = Image.open(ROOT / ATLAS).convert("RGBA")
    if original.size != packaged.size or raw != packaged.tobytes():
        raise SystemExit("Rebuilt pixels differ from the published sprite")
    print("Rebuilt all V3 frames successfully")


if __name__ == "__main__":
    main()
