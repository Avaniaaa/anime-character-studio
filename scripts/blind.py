"""Pack two matched studio views folders for offline, blind visual comparison."""
import argparse
import json
import math
from pathlib import Path
import secrets
import hashlib
import zlib
from studio import sha256


def anonymous_png(source, expected, target, size):
    # Blender can embed source paths in text chunks even without a visible stamp.
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected or data[:8] != bytes.fromhex("89504e470d0a1a0a"):
        raise ValueError("Expected an unchanged PNG capture.")
    result = bytearray(data[:8])
    i = 8
    while i + 12 <= len(data):
        end = i + 12 + int.from_bytes(data[i:i+4], "big")
        key = data[i+4:i+8]
        if end > len(data) or zlib.crc32(data[i+4:end-4]) != int.from_bytes(data[end-4:end], "big"):
            raise ValueError("Invalid PNG chunk.")
        if i == 8 and (key != b"IHDR" or data[16:24] != int(size).to_bytes(4, "big") * 2):
            raise ValueError("PNG dimensions disagree with views.json.")
        if key not in (b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME"):
            result.extend(data[i:end])
        if key == b"IEND":
            with target.open("xb") as f:
                f.write(result)
            return hashlib.sha256(result).hexdigest()
        i = end
    raise ValueError("Incomplete PNG.")


def load(path):
    doc = json.loads((path / "views.json").read_text("utf-8-sig"))
    if not doc["images"]:
        raise ValueError("No captured views.")
    for record in doc["images"]:
        name = record["file"]
        f = (path / name).resolve(strict=True)
        if f.parent != path or Path(name).name != name or f.suffix.lower() != ".png":
            raise ValueError("Expected local PNGs from a studio views folder.")
        if sha256(f) != record["sha256"]:
            raise ValueError(f"Image changed after capture: {name}")
    return doc


def check(a, b):
    for key in ("scene", "front", "layer", "size", "frames", "subframe", "hidden",
                "collection", "cycles_samples", "fps"):
        if a[key] != b[key]:
            raise ValueError(f"Match capture settings: {key}.")
    if len(a["images"]) != len(b["images"]):
        raise ValueError("Use identical view and pass selections.")
    def near(x, y):
        return len(x) == len(y) and all(math.isclose(u,v,abs_tol=1e-6,rel_tol=0)
                                       for u,v in zip(x,y))
    if not near(a["box"], b["box"]):
        raise ValueError("Reuse the first capture's --box for both.")
    for x, y in zip(a["images"], b["images"]):
        for k in ("engine", "yaw_elevation", "frame", "pass"):
            if x[k] != y[k]:
                raise ValueError(f"Mismatched {k}.")
        if not near(sum(x["camera_world"], []), sum(y["camera_world"], [])):
            raise ValueError("Camera matrices do not match.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folders", nargs=2, type=Path, metavar="VIEW_DIR")
    parser.add_argument("--out", type=Path, required=True, help="New directory.")
    args = parser.parse_args()
    try:
        paths = [p.resolve(strict=True) for p in args.folders]
        if paths[0] == paths[1]:
            raise ValueError("Supply two independent captures.")
        if any(p == args.out.resolve() or p in args.out.resolve().parents for p in paths):
            raise ValueError("Use an output folder outside both input folders.")
        docs = [load(p) for p in paths]
        check(*docs)
        args.out.mkdir(parents=True, exist_ok=False)
        public = args.out / "review"
        public.mkdir()
        order = [0,1]
        secrets.SystemRandom().shuffle(order)
        identity = {}
        public_hashes = {}
        for label, source in zip("AB", order):
            d = docs[source]
            public_hashes[label] = []
            identity[label] = {"folder": str(paths[source]), "source": d["source"], "sha256": d["sha256"]}
            for i, image in enumerate(d["images"]):
                target = public / f"{label}{i}.png"
                digest = anonymous_png(paths[source] / image["file"], image["sha256"], target, d["size"])
                if sha256(target) != digest:
                    raise ValueError("Incomplete image during copy.")
                public_hashes[label].append(digest)
        with (args.out/"key.json").open("x",encoding="utf-8") as f:
            json.dump(identity, f, indent=2, ensure_ascii=False)
        frames = [[r["pass"], r["frame"], *r["yaw_elevation"]] for r in docs[0]["images"]]
        js = json.dumps(frames,allow_nan=False).replace("<",r"\u003c")
        html = Path(__file__).with_name("compare.html").read_text("utf-8").replace("/*VIEWS*/[]", js)
        (public/"index.html").write_text(html,"utf-8")
        print(json.dumps({"review":str(public/"index.html"), "pairs":len(frames),
                          "same_image_files":public_hashes["A"] == public_hashes["B"]}))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

