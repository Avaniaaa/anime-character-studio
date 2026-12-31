"""Fit one rotation, scale and translation to fixed anchors. Keep check points separate."""
import base64
import hashlib
import json
import math
import struct


def point(value):
    if not isinstance(value, list) or len(value) != 2 or not all(
        type(x) in (int, float) and abs(x) < 1e8 for x in value
    ):
        raise ValueError("Use finite pixel coordinates [x,y].")
    return complex(*value)


def pairs(table):
    if not isinstance(table, dict):
        raise ValueError("Expected named pairs of reference and render coordinates.")
    result = {}
    for key, pair in table.items():
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"Expected two points for {key}.")
        result[key] = point(pair[0]), point(pair[1])
    return result


def align_view(image, guide, out):
    raster = image.read_bytes()
    if raster[:8] != b"\x89PNG\r\n\x1a\n" or raster[12:16] != b"IHDR" or len(raster) < 24:
        raise ValueError("Select a model view in PNG format.")
    w, h = struct.unpack(">II", raster[16:24])
    content = guide.read_bytes()
    data = json.loads(content.decode("utf-8-sig"))
    if (not isinstance(data, dict) or data.get("size") != [w, h] or
            not isinstance(data.get("reference"), str) or not data["reference"].strip()):
        raise ValueError("Provide a reference label and the exact render size [width,height].")
    anchors = pairs(data.get("anchors"))
    checks = pairs(data.get("checks", {}))
    paths = data.get("traces", {})
    if len(anchors) < 2 or not isinstance(paths, dict) or not (checks or paths):
        raise ValueError("Supply at least two distinct anchors and some checks or traces.")
    if anchors.keys() & checks.keys():
        raise ValueError("Keep held-out check points separate from alignment anchors.")
    n = len(anchors)
    a = sum(x for x, _ in anchors.values()) / n
    b = sum(y for _, y in anchors.values()) / n
    spread = sum(abs(x - a) ** 2 for x, _ in anchors.values())
    if spread < 1e-9:
        raise ValueError("Reference anchors coincide.")
    multiplier = sum((x - a).conjugate() * (y - b) for x, y in anchors.values()) / spread
    if abs(multiplier) < 1e-9:
        raise ValueError("Unusable alignment. Check correspondence and mirroring.")

    def project(x):
        return (x - a) * multiplier + b

    def vector(x):
        return [round(x.real, 4), round(x.imag, 4)]

    def xy(x):
        return f'{x.real:.3f},{x.imag:.3f}'

    def errors(table):
        return {name: {"render_minus_reference_px": vector(dst - project(src)),
                       "distance_px": round(abs(dst - project(src)), 4)}
                for name, (src, dst) in table.items()}

    line = max(1, min(w, h) / 700)
    encoded = base64.b64encode(raster).decode("ascii")
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
           f'<image width="{w}" height="{h}" xlink:href="data:image/png;base64,{encoded}"/>',
           f'<g fill="none" stroke="#00e5ff" stroke-width="{line}">']
    for name, path in paths.items():
        if not isinstance(path, list) or len(path) < 2:
            raise ValueError(f"Trace {name} needs at least two reference points.")
        pts = " ".join(xy(project(point(p))) for p in path)
        svg.append(f'<polyline points="{pts}"/>')
    for src, dst in checks.values():
        expected = project(src)
        svg.append(f'<polyline points="{xy(expected)} {xy(dst)}" stroke="#ff9933"/>')
        for pos, color in ((expected, "#00e5ff"), (dst, "#ff9933")):
            svg.append(f'<circle cx="{pos.real:.3f}" cy="{pos.imag:.3f}" r="{3*line}" stroke="{color}"/>')
    svg.append("</g></svg>")
    report = {"reference": data["reference"], "image": str(image.resolve()), "size": [w, h],
              "image_sha256": hashlib.sha256(raster).hexdigest(),
              "guide_sha256": hashlib.sha256(content).hexdigest(),
              "scale": abs(multiplier), "clockwise_degrees": math.degrees(math.atan2(multiplier.imag, multiplier.real)),
              "translation": vector(project(0)), "anchors": errors(anchors), "checks": errors(checks),
              "two_anchor_fit": n == 2, "traces": list(paths),
              "scope": "Measured point offsets in this projection only. Cyan is reference, orange is model."}
    out.mkdir(parents=True, exist_ok=False)
    (out / "overlay.svg").write_text("\n".join(svg), encoding="utf-8")
    (out / "offsets.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
