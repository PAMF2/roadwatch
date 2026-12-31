"""Feature extraction, once per still, cached (plan.md, 'Backbones'). One process, 3 threads, resumable.
Loop: refresh the pairing and the list (a1_pair.py, a2_lists.py), embed what is missing, sleep; stops when the
file cache/STOP exists, or after the freeze once nothing is left.

  cache/feat_dino_NNNNN.npz   keys, g [n, 768] (class token, mean patch token), grid [n, 20, 384] (4 x 5 pooled
                              patch tokens), stats [n, 10], thumb [n, 26, 32] grey
  cache/feat_res_NNNNN.npz    keys, g [n, 512] (mean of layer 4), grid [n, 12, 512] (3 x 4 pooled)
"""
import glob, os, subprocess, sys, time
NTHREADS = int(os.environ.get("CAM_THREADS", "3"))
os.environ["OMP_NUM_THREADS"] = str(NTHREADS); os.environ["MKL_NUM_THREADS"] = str(NTHREADS)
os.environ["HF_HOME"] = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/") + "/weights/hf"
os.environ["HF_HUB_OFFLINE"] = "1"
import numpy as np, pandas as pd, torch
from PIL import Image
from common import *
from backbones import load_backbone, prep, image_stats

torch.set_num_threads(NTHREADS)
BATCH = 32


def done_keys(tag):
    out = set()
    for p in glob.glob(CACHE + "/feat_%s_*.npz" % tag):
        if p.endswith(".tmp.npz"): continue
        try: out.update(np.load(p)["keys"].tolist())
        except Exception as e: print("bad part", p, e, flush=True)
    return out


def next_part(tag):
    n = [int(os.path.basename(p)[-9:-4]) for p in glob.glob(CACHE + "/feat_%s_*.npz" % tag) if not p.endswith(".tmp.npz")]
    return max(n) + 1 if n else 0


def run(tag, net, keys, budget_s):
    """Embed keys in batches; a part file every 1024 stills. Returns the number done."""
    t_end = time.time() + budget_s; buf = {"keys": [], "g": [], "grid": [], "stats": [], "thumb": []}; n = 0
    def flush():
        if not buf["keys"]: return
        p = CACHE + "/feat_%s_%05d.npz" % (tag, next_part(tag))
        z = {"keys": np.array(buf["keys"]), "g": np.concatenate(buf["g"]).astype(np.float16), "grid": np.concatenate(buf["grid"]).astype(np.float16)}
        if tag == "dino": z["stats"] = np.array(buf["stats"], np.float32); z["thumb"] = np.array(buf["thumb"], np.uint8)
        np.savez(p + ".tmp.npz", **z); os.replace(p + ".tmp.npz", p)
        for v in buf.values(): v.clear()
    for a in range(0, len(keys), BATCH):
        if time.time() > t_end or os.path.exists(CACHE + "/STOP"): break
        xs, ks = [], []
        for key in keys[a:a + BATCH]:
            try: im = Image.open(CAMS + "/" + key).convert("RGB")
            except Exception: continue
            xs.append(prep(im, tag)); ks.append(key)
            if tag == "dino":
                s, th = image_stats(im); buf["stats"].append(s); buf["thumb"].append(th)
        if not xs: continue
        with torch.inference_mode():
            g, grid = net(torch.stack(xs))
        buf["keys"] += ks; buf["g"].append(g.numpy()); buf["grid"].append(grid.numpy()); n += len(ks)
        if len(buf["keys"]) >= 1024: flush()
    flush()
    return n


if __name__ == "__main__":
    nets = {t: load_backbone(t) for t in ("dino", "res")}
    py = sys.executable; env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS=str(min(2, NTHREADS)))
    refreshed = 0
    while not os.path.exists(CACHE + "/STOP"):
        late = time.time() > T_FREEZE + 60              # after the freeze: one last refresh, then drain and stop
        if time.time() - refreshed > 1200 or (late and refreshed < T_FREEZE + 60):
            refreshed = time.time()
            for s in ("a1_pair.py", "a2_lists.py"):
                r = subprocess.run([py, s], cwd=HERE, env=env, capture_output=True, text=True)
                if r.returncode: print(s, "failed", r.stderr[-400:], flush=True)
        T = pd.read_csv(CACHE + "/todo.csv")
        left = 0
        # order: dense daytime set with DINOv2, the same with ResNet18, then sequences and night windows
        for tag, sel, budget in (("dino", T.prio == 0, 360), ("res", T.resnet == 1, 120), ("dino", T.prio > 0, 480)):
            have = done_keys(tag); keys = [k for k in T.key[sel] if k not in have]
            t = time.time(); n = run(tag, nets[tag], keys, budget); left += len(keys) - n
            print(time.strftime("%H:%M"), tag, "embedded", n, "of", len(keys), "in", round(time.time() - t), "s", flush=True)
        if left == 0:
            if late and refreshed >= T_FREEZE + 60: break
            time.sleep(min(240, max(20, T_FREEZE + 70 - time.time())))
    print("extractor stopped", flush=True)
