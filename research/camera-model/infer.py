"""Camera outputs for one still (and an optional earlier still of the same camera). CPU, no GPU needed.

  python infer.py STILL [REFERENCE]        STILL / REFERENCE = a file path or an https address; prints JSON

  from infer import CameraModel
  m = CameraModel()                        # loads the backbone and the heads once (a few seconds)
  out = m.predict(still, reference=None, sun=None, stored_reference=False)

Outputs (see handover.md for how to use them):
  picture_ok         False = "unavailable" card or blank frame; the other outputs are then meaningless
  congested_score    0-1, higher = the still looks like slow traffic (not a calibrated probability)
  congested          True when the score passes the stricter threshold fixed on the training span
  congested_loose    True at the looser threshold
  speed_mph          rough estimate of the lowest speed the nearby sensors would report
  usable_score       how well stills of such a view related to the sensors in training (higher = better); usable
  with a reference still (same camera, 30 to 60 minutes earlier; stored_reference=True when it is one of the
  "previous" pictures Caltrans keeps for the camera, False when it is a still you fetched live earlier):
  worse_score        0-1, traffic got worse than at the reference
  confirm_score      the incident confirmer's score; confirm_top20 / top10 / top5 = above what 80% / 90% / 95% of
                     calm moments scored in training
  seconds            computing time of this call (fetching not counted)

Nothing is written to disk; a picture fetched from an address lives in memory for the call only."""
import io, json, os, pickle, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "3")
HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
os.environ.setdefault("HF_HOME", HERE + "/weights/hf"); os.environ.setdefault("HF_HUB_OFFLINE", "1")
import numpy as np, torch
from PIL import Image
sys.path.insert(0, HERE)
from backbones import load_backbone, prep, image_stats
from lib import gate
from stagea import ModelA
from stageb import seq_values, apply_B

AGENT = {"User-Agent": "roadwatch research prototype (https://github.com/PAMF2)"}


def sigmoid(x): return float(1.0 / (1.0 + np.exp(-float(x))))


class CameraModel:
    def __init__(self):
        self.A = ModelA("A"); self.E = ModelA("B"); self.tag = self.A.tag
        assert self.E.tag == self.tag, "the two stage A copies use different backbones"
        self.B = pickle.load(open(HERE + "/model/stageB.pkl", "rb"))
        self.net = load_backbone(self.tag)
        with torch.inference_mode(): self.net(torch.zeros(1, 3, 224, 280) if self.tag == "dino" else torch.zeros(1, 3, 256, 320))

    @staticmethod
    def load(src):
        """File path, https address, bytes or PIL image -> PIL RGB image."""
        if isinstance(src, Image.Image): return src.convert("RGB")
        if isinstance(src, (bytes, bytearray)): return Image.open(io.BytesIO(src)).convert("RGB")
        if str(src).startswith(("http://", "https://")):
            import urllib.request
            return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(src, headers=AGENT), timeout=20).read())).convert("RGB")
        return Image.open(src).convert("RGB")

    def predict(self, still, reference=None, sun=None, stored_reference=False):
        ims = [self.load(still)] + ([self.load(reference)] if reference is not None else [])
        t0 = time.perf_counter()
        with torch.inference_mode():
            g, grid = self.net(torch.stack([prep(im, self.tag) for im in ims]))
        g, grid = g.numpy(), grid.numpy()
        st = [image_stats(im) for im in ims]; stats = np.stack([s for s, _ in st]); thumb = np.stack([t for _, t in st])
        ok = gate(stats)
        lg, sp, oc = self.A.single(g, grid); us = self.A.usable(g, stats); thr = self.A.B["thr"]; ut = self.A.B["usable"].get("thr", 0.0)
        out = {"picture_ok": bool(ok[0]), "congested_score": round(sigmoid(lg[0]), 4), "congested": bool(lg[0] >= thr["recall50"]),
               "congested_loose": bool(lg[0] >= thr["recall80"]), "speed_mph": round(float(sp[0]), 1),
               "usable_score": round(float(us[0]), 3), "usable": bool(us[0] >= ut)}
        if reference is not None:
            out["reference_ok"] = bool(ok[1])
            pa, pb = np.array([0]), np.array([1])
            _, an, d = seq_values(lg, sp, oc, us, g, thumb, pa, pb, np.nan, False)
            out["worse_score"] = round(sigmoid(self.A.pair(an[None], d[None])[0]), 4)
            # the confirmer reads the early copy of stage A, as in its training
            lge, spe, oce, hid = self.E.single(g, grid, hidden=True); use = self.E.usable(g, stats)
            x, an, d = seq_values(lge, spe, oce, use, g, thumb, pa, pb, np.nan if sun is None else float(sun), stored_reference)
            x[10] = self.E.pair(an[None], d[None])[0]
            if self.B.get("rep") == "hid": d = hid[0] - hid[1]
            s = float(apply_B(self.B["model"], x[None], d[None])[0]); out["confirm_score"] = round(s, 4)
            for name in ("top20", "top10", "top5"): out["confirm_" + name] = bool(s >= self.B["thr"][name])
        out["seconds"] = round(time.perf_counter() - t0, 3)
        return out


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    t = time.time(); m = CameraModel(); load_s = round(time.time() - t, 1)
    o = m.predict(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    o2 = m.predict(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)       # second call: the steady-state time
    o["seconds_first_call"] = o["seconds"]; o["seconds"] = o2["seconds"]; o["load_seconds"] = load_s
    print(json.dumps(o, indent=1))
