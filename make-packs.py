"""Puts the wallpapers into a few big files, so a TV gets many of them in one go.

    python make-packs.py          makes packs/ from jpg/ (needs: pip install pillow)
    git add packs; git commit     the packs have to be in a commit first
    python make-packs.py --list   writes packs/list.json, which names that commit; commit it and push

list.json: at = the commit with the packs, packs = file, size and what is inside, one after another: name, kind, bytes, first 16 letters of its SHA-256.
Kinds: w = the picture (WebP, 1920 x 1080), s = small picture, d = depth. s and d are only there for wallpapers that came after the app (in-the-app.txt).
Packs that exist stay as they are; new wallpapers get a new one.
app = the small pictures and depths that are built into the app, also WebP, in one file."""
import hashlib, io, json, pathlib, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
R = pathlib.Path(__file__).resolve().parent; P = R / "packs"; L = P / "list.json"; EACH = 12
START = "jjk-gojo-throne spider-man potter-hogwarts-legacy ghost-of-tsushima lofi-girl marvel-iron-man your-name demon-slayer-tanjiro".split()   # these are inside the app already
rows = [l.strip().split("|") for l in (R / "walls.txt").read_text(encoding="utf-8").splitlines() if l.count("|") >= 5]; sets = {r[0]: r[2] for r in rows}
git = lambda *a: subprocess.run(["git", "-C", str(R), *a], capture_output=True, text=True, check=True).stdout.strip()
old = json.loads(L.read_text(encoding="utf-8")) if L.exists() else {"v": 1, "at": "", "packs": []}

if "--list" in sys.argv:
    if git("status", "--porcelain", "--", "packs").replace("M packs/list.json", "").replace("?? packs/list.json", "").strip(): sys.exit("Commit the packs first.")
    old["at"] = git("log", "-1", "--format=%H", "--", "packs/*.bin", "*.astc", "jpg")
    for p in old["packs"] + [old["app"]]: assert git("cat-file", "-s", f'{old["at"]}:packs/{p["file"]}') == str(p["size"]), p["file"]
    L.write_text(json.dumps(old, separators=(",", ":")), encoding="utf-8", newline="\n"); print("list.json points at", old["at"]); sys.exit()

from PIL import Image
P.mkdir(exist_ok=True); known = P / "in-the-app.txt"
if not known.exists(): known.write_text("\n".join(sets) + "\n", encoding="utf-8", newline="\n")
base = set(known.read_text(encoding="utf-8").split())
packs = [p for p in old["packs"] if (P / p["file"]).exists() and all(i[0] in sets for i in p["items"])]; have = {i[0] for p in packs for i in p["items"]}
def picture(n):
    im = Image.open(R / "jpg" / (n + ".jpg")).convert("RGB").resize((1920, 1080), Image.LANCZOS); b = io.BytesIO(); im.save(b, "WEBP", quality=88, method=6, use_sharp_yuv=True); return b.getvalue()
def small(folder, n, q):
    f = R / folder / (n + ".jpg"); b = io.BytesIO()
    if not f.exists(): return b""   # a flat wallpaper has no depth
    Image.open(f).convert("RGB").save(b, "WEBP", quality=q, method=6); return b.getvalue()
def parts(n):
    a = [("w", picture(n))]
    if n not in base: a.append(("s", (R / "thumbs" / (n + ".jpg")).read_bytes())); d = R / "depth" / (n + ".jpg"); a += [("d", d.read_bytes())] if d.exists() else []
    return n, a
new = [n for n in sets if n not in have]; first = [n for n in START if n in new]; rest = [n for n in new if n not in first]
groups = {}; [groups.setdefault(sets[n], []).append(n) for n in rest]; mixed = []   # a bit of everything in each pack
while any(groups.values()): mixed += [g.pop(0) for g in groups.values() if g]
with ThreadPoolExecutor(8) as x: done = dict(x.map(parts, first + mixed))
for names in ([first] if first else []) + [mixed[i:i + EACH] for i in range(0, len(mixed), EACH)]:
    body, items = b"", []
    for n in names:
        for k, b in done[n]: items.append([n, k, len(b), hashlib.sha256(b).hexdigest()[:16]]); body += b
    f = hashlib.sha256(body).hexdigest()[:12] + ".bin"; (P / f).write_bytes(body); packs.append({"file": f, "size": len(body), "items": items}); print(f, len(names), "wallpapers", round(len(body) / 1e6, 2), "MB", flush=True)
app = old.get("app")
if not app or not (P / app["file"]).exists() or {i[0] for i in app["items"]} != base:
    body, items = b"", []
    with ThreadPoolExecutor(8) as x: light = list(x.map(lambda n: (n, [("s", small("thumbs", n, 82)), ("d", small("depth", n, 85))]), sorted(base)))
    for n, a in light:
        for k, b in a:
            if b: items.append([n, k, len(b), hashlib.sha256(b).hexdigest()[:16]]); body += b
    f = hashlib.sha256(body).hexdigest()[:12] + ".bin"; (P / f).write_bytes(body); app = {"file": f, "size": len(body), "items": items}; print(f, "for inside the app", round(len(body) / 1e6, 2), "MB")
for f in P.glob("*.bin"):
    if f.name not in {p["file"] for p in packs + [app]}: f.unlink(); print("gone:", f.name)
L.write_text(json.dumps({"v": 1, "at": old["at"], "app": app, "packs": packs}, separators=(",", ":")), encoding="utf-8", newline="\n"); print(sum(p["size"] for p in packs) / 1e6, "MB in", len(packs), "packs")
