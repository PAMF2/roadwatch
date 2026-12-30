"""Copies each case's stills to random names in blind/, builds one sheet per case, writes key.json. See plan.md.
Prints counts only. The key is not opened before judgments.sha256 exists."""
import json, os, random, secrets, shutil
from PIL import Image
import common as C

if os.path.exists(C.HERE + "/key.json"): raise SystemExit("key.json exists: the blind set is already built")
cases = json.load(open(C.HERE + "/cases.json", encoding="utf-8"))["cases"]
rng = random.Random(secrets.randbits(64))               # order not reproducible from the script text
items = [(c, 0) for c in cases] + [(c, 1) for c in rng.sample(cases, 30)]
rng.shuffle(items)
os.makedirs(C.HERE + "/blind", exist_ok=True)
names = rng.sample(range(100000, 999999), 4 * len(items))
key = {}
for n, (c, rep) in enumerate(items):
    sheet = Image.new("RGB", (4 * 320 + 3 * 6, 260), (255, 0, 255))
    stills = {}
    for j, slot in enumerate(("ref", "t0", "a1", "a2")):
        name = "%d.jpg" % names[4 * n + j]
        shutil.copyfile(c["stills"][slot], C.HERE + "/blind/" + name)
        stills[slot] = name
        try: im = Image.open(C.HERE + "/blind/" + name).convert("RGB").resize((320, 260))
        except Exception: im = Image.new("RGB", (320, 260), (0, 0, 0))
        sheet.paste(im, (j * 326, 0))
    sheet.save(C.HERE + "/blind/s%03d.jpg" % n, quality=92)
    key["s%03d" % n] = {"case": c["case"], "repeat": rep, "stills": stills}
json.dump(key, open(C.HERE + "/key.json", "w", encoding="utf-8", newline="\n"), indent=0)
print("sheets", len(items), "stills copied", 4 * len(items))
