# list arXiv search hits (raw/q_*.xml) from 2022 on: id, date, title, first 200 chars of abstract
import glob, re, sys, xml.etree.ElementTree as ET
ns = {"a": "http://www.w3.org/2005/Atom"}
seen = set()
out = []
for p in sorted(glob.glob("raw/q_*.xml"), key=lambda s: int(re.findall(r"\d+", s)[-1])):
    try:
        root = ET.parse(p).getroot()
    except Exception as e:
        out.append(f"## {p} unreadable {e}"); continue
    out.append(f"## {p}")
    for e in root.findall("a:entry", ns):
        i = e.find("a:id", ns).text.split("/abs/")[-1]
        d = e.find("a:published", ns).text[:10]
        if d < "2022" or i in seen: continue
        seen.add(i)
        t = " ".join(e.find("a:title", ns).text.split())
        s = " ".join(e.find("a:summary", ns).text.split())
        out.append(f"{i} {d} {t} :: {s[:int(sys.argv[1]) if len(sys.argv)>1 else 160]}")
open("raw/hits.txt", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print(len(seen))
