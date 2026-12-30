# fetch arXiv abstract (API) and HTML full text of given IDs into raw/<id>.abs.txt and raw/<id>.html.txt; 3 s apart
import sys, re, time, html, urllib.request, os
def get(u):
    try:
        return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "replace")
    except Exception as e:
        return "ERR " + str(e)
for i in sys.argv[1:]:
    pa, ph = f"raw/{i}.abs.txt", f"raw/{i}.html.txt"
    if not os.path.exists(pa):
        x = get("https://export.arxiv.org/api/query?id_list=" + i)
        t = re.search(r"<entry>.*?<title>(.*?)</title>", x, re.S); s = re.search(r"<summary>(.*?)</summary>", x, re.S)
        d = re.search(r"<published>(.*?)</published>", x)
        open(pa, "w", encoding="utf-8", newline="\n").write(f"{i} {d.group(1)[:10] if d else ''}\n{' '.join(t.group(1).split()) if t else x[:200]}\n{' '.join(s.group(1).split()) if s else ''}\n")
        time.sleep(3)
    if not os.path.exists(ph):
        x = get("https://arxiv.org/html/" + i)
        x = re.sub(r"<(script|style|math)[^>]*>.*?</\1>", " ", x, flags=re.S)
        x = html.unescape(re.sub(r"<[^>]+>", " ", x))
        x = re.sub(r"[ \t]+", " ", x); x = re.sub(r"\n\s*\n+", "\n", x)
        open(ph, "w", encoding="utf-8", newline="\n").write(x)
        time.sleep(3)
    print(i, os.path.getsize(pa), os.path.getsize(ph))
