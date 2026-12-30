"""Not part of the evaluator. Keeps the evaluator busy: reads candidate names from queue.txt (one per line, appended while it runs) and
runs `python evaluate.py cands/<name>.py --phase search`, at most `slots.txt` at a time (1 thread each).
Stops launching after 50 minutes and ends when its runs end.   python pool.py"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", EVOLVE_THREADS="1")
started, running, tries, t0 = set(), {}, {}, time.time()
done_before = {f[:-5] for f in os.listdir(os.path.join(HERE, "runs", "search")) if f.endswith(".json")}
while True:
    with open(os.path.join(HERE, "queue.txt"), encoding="utf-8") as f:
        names = [l.strip() for l in f if l.strip()]
    with open(os.path.join(HERE, "slots.txt"), encoding="utf-8") as f:
        slots = int(f.read().strip() or 0)
    for n, p in list(running.items()):
        if p.poll() is not None:
            del running[n]
            # a run that died because the shared machine had no memory left is not the candidate's fault:
            # the failed result is kept in runs/search/failed/ and the candidate is run again (at most twice)
            jp = os.path.join(HERE, "runs", "search", n + ".json")
            try:
                with open(jp, encoding="utf-8") as f:
                    r = json.load(f)
            except (OSError, ValueError):
                r = {}
            if "MemoryError" in (r.get("error") or "") and tries.get(n, 0) < 2:
                tries[n] = tries.get(n, 0) + 1
                os.makedirs(os.path.join(HERE, "runs", "search", "failed"), exist_ok=True)
                os.replace(jp, os.path.join(HERE, "runs", "search", "failed", f"{n}_memory_{tries[n]}_{int(time.time())}.json"))
                started.discard(n)
    pending = [n for n in names if n not in started and n not in done_before and n != "STOP"]
    young = time.time() - t0 < 50 * 60
    while young and pending and len(running) < slots:
        n = pending.pop(0)
        out = open(os.path.join(HERE, "runs", "pool.out"), "a", encoding="utf-8", newline="\n")
        running[n] = subprocess.Popen([sys.executable, os.path.join(HERE, "evaluate.py"), f"cands/{n}.py", "--phase", "search"],
                                      stdout=out, stderr=subprocess.STDOUT, cwd=HERE, env=env)
        started.add(n)
    if not running and (not young or "STOP" in names):
        break
    time.sleep(5)
