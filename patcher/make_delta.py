"""Dev tool: add/replace a game build in patch_data/ (manifest + delta).

usage: python make_delta.py <vanilla data.win> <patched data.win> <build label> [patch_version]
e.g.   python make_delta.py data.win.vanilla_26413919 data_patched.win 26413919 2026.11.12
Existing builds in the manifest are kept; the same label is replaced.
"""
import json
import os
import sys
import time

import deltalib

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    van, pat, label = sys.argv[1], sys.argv[2], sys.argv[3]
    ver = sys.argv[4] if len(sys.argv) > 4 else time.strftime("%Y.%m.%d")
    out_dir = os.path.join(HERE, "patch_data")
    os.makedirs(out_dir, exist_ok=True)
    mpath = os.path.join(out_dir, "manifest.json")
    manifest = {"game": "Nubby's Number Factory", "builds": []}
    if os.path.isfile(mpath):
        old_m = json.load(open(mpath))
        if "builds" in old_m:
            manifest = old_m
        else:  # migrate v1 single-build manifest
            e = old_m["files"][0]
            e["delta"] = "data.win.25109973.delta"
            os.replace(os.path.join(out_dir, "data.win.delta"),
                       os.path.join(out_dir, e["delta"]))
            manifest["builds"].append({"label": "25109973", "files": [e]})
    old = open(van, "rb").read()
    new = open(pat, "rb").read()
    t = time.time()
    delta = deltalib.make_delta(old, new)
    dname = f"data.win.{label}.delta"
    dp = os.path.join(out_dir, dname)
    open(dp, "wb").write(delta)
    print(f"delta {len(delta):,} bytes in {time.time()-t:.0f}s")
    tmp = dp + ".check"
    h = deltalib.apply_delta(van, dp, tmp)
    os.remove(tmp)
    assert h == deltalib.sha256_file(pat), "round trip mismatch"
    entry = {"name": "data.win", "delta": dname,
             "vanilla_sha256": deltalib.sha256_file(van), "vanilla_size": len(old),
             "patched_sha256": h, "patched_size": len(new)}
    # Remember the hashes of earlier patch versions for this build, so the
    # patcher can tell "an older Archipelago patch" apart from "unknown file".
    superseded = []
    for b in manifest["builds"]:
        if b["label"] == label:
            prev = b["files"][0]
            superseded = list(prev.get("superseded_patched_sha256", []))
            if prev["patched_sha256"] != h and prev["patched_sha256"] not in superseded:
                superseded.append(prev["patched_sha256"])
    entry["superseded_patched_sha256"] = superseded
    manifest["builds"] = [b for b in manifest["builds"] if b["label"] != label]
    manifest["builds"].append({"label": label, "files": [entry]})
    manifest["patch_version"] = ver
    json.dump(manifest, open(mpath, "w"), indent=2)
    print("round trip OK; manifest updated:", [b["label"] for b in manifest["builds"]])


if __name__ == "__main__":
    main()
