"""Download the three public files (one request at a time), check sha256. Skips files already present and correct."""
import hashlib
import os
import sys
import urllib.request

from common import DATA, WORK, write_json

UA = "Tokens4Humanity research (https://github.com/Tokens4Humanity)"
FILES = [
    ("PEMS-BAY.csv", "https://zenodo.org/api/records/5146275/files/PEMS-BAY.csv/content",
     "c39dc8f5f3a7f1e9e9deeab1f3fdfa7b87d2b4e45b4075d4c3bd3c62c3051ef2"),
    ("PEMS-BAY-META.csv", "https://zenodo.org/api/records/5146275/files/PEMS-BAY-META.csv/content",
     "70e20aca2cc019c100eb83e13811845e801aca366051009327f027648f662213"),
    ("crashes_2017.csv", "https://publish.data.ca.gov/dataset/80c6a49d-c6b3-40ba-86d8-379c9741b4be/resource/"
                         "4784664d-b7cf-4427-af25-7c7307bad56c/download/crashes_2017.csv",
     "009a9e86be7c5de8e233360052e8e3c22e7b3bcff636081a77fca60a588af61f"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


os.makedirs(DATA, exist_ok=True)
out = []
for name, url, want in FILES:
    p = os.path.join(DATA, name)
    if not (os.path.exists(p) and sha256(p) == want):
        print("downloading", url, flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r, open(p + ".part", "wb") as f:
            for b in iter(lambda: r.read(1 << 20), b""):
                f.write(b)
        os.replace(p + ".part", p)
    got = sha256(p)
    out.append({"file": name, "url": url, "bytes": os.path.getsize(p), "sha256": got, "matches_recorded": got == want})
    print(name, os.path.getsize(p), got, "OK" if got == want else "DIFFERENT FROM THE HASH RECORDED IN sources.md")
write_json(os.path.join(WORK, "fetched.json"), out)
if not all(o["matches_recorded"] for o in out):
    sys.exit("a source file changed since sources.md was written; results may differ")
