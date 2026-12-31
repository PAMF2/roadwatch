# %% [markdown]
# # Camera model on a GPU: stage A (see traffic), stage B (confirm a collision), V-JEPA 2 on the camera side
# Runs top to bottom on a Colab T4 without edits. It asks for `dataset.zip` only when `/content/dataset.zip` is absent.
# Same splits and measures as `plan.md`: cameras held out by hash, stage A test = stills from 15:15 Pacific, stage B
# test = anchors from 14:00 Pacific. Nothing is tuned on the test span.
#
# **Robust by design**: every stage runs inside its own guard. If a stage fails, its error goes to `metrics.json`
# (`stages`), the notebook goes on, and later stages use what exists. Weights, predictions and features are cached
# in `/content/work`; running the notebook again in the same runtime resumes from the caches.
#
# Output: `outputs.zip` (weights, `metrics.json`, per-still and per-sequence scores of every method), downloaded at
# the end. The stills are private: delete the runtime when done.

# %%
import gc, io, json, math, os, random, sys, time, traceback, zipfile
TINY = os.environ.get("TINY") == "1"                      # CPU smoke test of this notebook, not for Colab
# Starts from an empty machine. Colab: /content. Kaggle: /kaggle/working for everything written, and the data from
# /kaggle/input (a private Kaggle dataset made from dataset.zip is mounted there, unpacked or as the zip).
# Every place can be set by an environment variable: DATASET_ZIP, DATA_DIR (already unpacked data), WORK_DIR, OUTPUT_ZIP.
KAGGLE = os.path.isdir("/kaggle/working")
ROOT = "/kaggle/working" if KAGGLE else "/content"
ZIP = os.environ.get("DATASET_ZIP", ROOT + "/dataset.zip")
WORK = os.environ.get("WORK_DIR", ROOT + "/work")
OUT = os.environ.get("OUTPUT_ZIP", ROOT + "/outputs.zip")
DATA = os.environ.get("DATA_DIR", "")                     # folder holding index.parquet and stills/
def _find(name, base="/kaggle/input"):
    for d, _, f in os.walk(base):
        if name in f: return d
    return ""
os.makedirs(WORK, exist_ok=True)
if not DATA and not os.path.exists(WORK + "/unpacked.done"):
    DATA = _find("index.parquet")                         # mounted, already unpacked: read in place, nothing copied
    if not DATA and _find("dataset.zip"): ZIP = _find("dataset.zip") + "/dataset.zip"
if not DATA:
    if not os.path.exists(WORK + "/unpacked.done"):
        if not os.path.exists(ZIP):
            from google.colab import files                # Colab only; elsewhere put the zip at DATASET_ZIP
            up = files.upload()                           # choose dataset.zip
            name = next(iter(up)); del up
            os.makedirs(os.path.dirname(ZIP), exist_ok=True); os.replace(name, ZIP)
        with zipfile.ZipFile(ZIP) as z: z.extractall(WORK)
        open(WORK + "/unpacked.done", "w").write("ok")
    DATA = WORK
print("data in", DATA, "| work in", WORK, "| stills", sum(len(f) for _, _, f in os.walk(DATA + "/stills")))

# %%
import numpy as np, pandas as pd, torch, torchvision
from PIL import Image
from scipy.stats import rankdata, spearmanr
from sklearn.linear_model import LogisticRegression
DEV = "cuda" if torch.cuda.is_available() else "cpu"
AMP = DEV == "cuda"
HALF = torch.float16 if AMP else torch.float32
print("torch", torch.__version__, "| device", DEV, torch.cuda.get_device_name(0) if AMP else "")
SEED = 0
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
X = pd.read_parquet(DATA + "/index.parquet")
SEQ = pd.read_parquet(DATA + "/sequences.parquet")
K = json.load(open(DATA + "/constants.json"))
X = X[[os.path.exists(DATA + "/" + p) for p in X.path]].reset_index(drop=True)
X["i"] = np.arange(len(X)); ROW = dict(zip(X.key, X.i))
MON = X.source.isin(["mon", "mon2"]).values
print("stills", len(X), "| cameras", X.k.nunique(), "| held-out cameras", X[X.heldout_camera == 1].k.nunique())
print("stage A stills by span and camera group (rows with a sensor value):")
print(X[np.isfinite(X.vmin)].groupby(["span_A", "heldout_camera"]).agg(stills=("k", "size"), cameras=("k", "nunique"),
      congested=("cong", lambda c: int((c == 1).sum()))).to_string())
print("stage B sequences:"); print(SEQ.groupby(["cons", "label", "span", "heldout_camera"]).size().unstack(["span", "heldout_camera"]).fillna(0).astype(int).to_string())
EPOCHS_A = 1 if TINY else 6
EPOCHS_B = 1 if TINY else 4
BATCH = 8 if TINY else 48
NB = 200 if TINY else 1000                                # bootstrap draws
SIZE = {"dino": (224, 280), "res": (256, 320)}            # height, width
METRICS = {"constants": K, "tiny": TINY, "stages": {}}

def save_metrics():
    json.dump(METRICS, open(WORK + "/metrics.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))

def done(stage, t0, **info):
    METRICS["stages"][stage] = {"ok": True, "seconds": round(time.time() - t0), **info}; save_metrics()
    print("[stage ok] %s, %d s" % (stage, time.time() - t0), flush=True)

def fail(stage, e):
    METRICS["stages"][stage] = {"ok": False, "error": repr(e), "traceback": traceback.format_exc()}; save_metrics()
    print("[STAGE FAILED, going on] %s: %r\n%s" % (stage, e, traceback.format_exc()), flush=True)
    gc.collect()
    if AMP: torch.cuda.empty_cache()

def cache_arrays(name, n, fn):
    """fn() -> tuple of arrays; saved as WORK/<name>.npz and reused when the file exists with n rows."""
    p = WORK + "/cache_%s.npz" % name
    if os.path.exists(p):
        try:
            z = np.load(p); arr = tuple(z["a%d" % j] for j in range(len(z.files)))
            if len(arr[0]) == n: print("  reused", os.path.basename(p)); return arr
        except Exception: pass
    arr = fn(); np.savez(p + ".tmp.npz", **{"a%d" % j: a for j, a in enumerate(arr)}); os.replace(p + ".tmp.npz", p)
    return arr

# %% [markdown]
# ## Measures (the same definitions as on the CPU)

# %%
def auc(y, s):
    y = np.asarray(y, bool); s = np.asarray(s, float); n1, n0 = y.sum(), (~y).sum()
    if n1 == 0 or n0 == 0: return float("nan")
    r = rankdata(s); return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

def boot_auc(y, s, groups, n=1000, seed=0):
    """AUC and a 95% interval from a bootstrap over cameras."""
    y = np.asarray(y, bool); s = np.asarray(s, float); a = auc(y, s)
    if a != a: return a, float("nan"), float("nan")
    ug, gi = np.unique(np.asarray(groups), return_inverse=True); idx = [np.nonzero(gi == j)[0] for j in range(len(ug))]
    rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        pick = np.concatenate([idx[j] for j in rng.integers(0, len(ug), len(ug))]); v = auc(y[pick], s[pick])
        if v == v: out.append(v)
    if len(out) < n / 2: return a, float("nan"), float("nan")
    return a, float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

def prec_at_recall(y, s, recall):
    y = np.asarray(y, bool); s = np.asarray(s, float)
    if y.sum() == 0: return float("nan")
    o = np.argsort(-s, kind="stable"); tp = np.cumsum(y[o]); k = min(int(np.searchsorted(tp, math.ceil(recall * y.sum()))), len(o) - 1)
    return float(tp[k] / (k + 1))

def row_A(name, y, s, cams):
    """One line of a stage A table: y in {0, 1, nan}."""
    m = np.isfinite(y) & np.isfinite(s); y, s, cams = y[m] == 1, s[m], cams[m]
    a, lo, hi = boot_auc(y, s, cams, NB)
    return {"cell": name, "stills": int(len(y)), "congested": int(y.sum()), "cameras": int(len(set(cams))), "cameras_congested": int(len(set(cams[y]))),
            "auc": a, "lo": lo, "hi": hi, "prec_at_recall50": prec_at_recall(y, s, 0.5), "prec_at_recall80": prec_at_recall(y, s, 0.8),
            "share_congested": float(y.mean()) if len(y) else float("nan")}

def show(rows, title):
    pd.set_option("display.width", 320); pd.set_option("display.max_columns", 40)
    print("\n" + title); print(pd.DataFrame(rows).round(3).to_string(index=False))

def flagged_at(y, s, share):
    neg = s[~y]
    if len(neg) == 0 or y.sum() == 0: return float("nan")
    return float((s[y] > np.quantile(neg, 1 - share)).mean())

# %% [markdown]
# ## Stills, the image rule, augmentation for fixed cameras
# A fixed camera never flips or rotates, so the augmentation is a small shift and zoom, exposure, contrast, gamma and
# noise. No flip, no rotation, no colour swap.

# %%
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1); STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)

class Stills(torch.utils.data.Dataset):
    """Returns the still as uint8 [3, 256, 320] and the two numbers of the image rule (white share, grey spread)."""
    def __init__(self, idx): self.idx = np.asarray(idx)
    def __len__(self): return len(self.idx)
    def __getitem__(self, j):
        i = int(self.idx[j])
        try: im = Image.open(DATA + "/" + X.path.values[i]).convert("RGB")
        except Exception: im = Image.new("RGB", (320, 256), (255, 255, 255))
        a = np.asarray(im.resize((320, 256), Image.BILINEAR)); g = a.mean(2)
        return torch.from_numpy(a.transpose(2, 0, 1).copy()), torch.tensor([(g > 240).mean(), g.std()], dtype=torch.float32), i

def loader(idx, shuffle=False, sampler=None, bs=None):
    return torch.utils.data.DataLoader(Stills(idx), batch_size=bs or BATCH, shuffle=shuffle, sampler=sampler, num_workers=0 if TINY else 2,
                                       drop_last=False, persistent_workers=False)

def prepare(x, tag, train):
    """uint8 batch -> normalised float on the device at the backbone's size, with augmentation when training."""
    x = x.to(DEV).float() / 255.0; n = len(x)
    if train:
        s = 1 - 0.15 * torch.rand(n, device=DEV); tx = (torch.rand(n, device=DEV) - 0.5) * 0.12; ty = (torch.rand(n, device=DEV) - 0.5) * 0.12
        th = torch.zeros(n, 2, 3, device=DEV); th[:, 0, 0] = s; th[:, 1, 1] = s; th[:, 0, 2] = tx; th[:, 1, 2] = ty
        x = torch.nn.functional.grid_sample(x, torch.nn.functional.affine_grid(th, (n, 3, *SIZE[tag]), align_corners=False),
                                            mode="bilinear", padding_mode="border", align_corners=False)
        gain = 1 + 0.4 * (torch.rand(n, 1, 1, 1, device=DEV) - 0.5); gamma = torch.exp(0.5 * (torch.rand(n, 1, 1, 1, device=DEV) - 0.5))
        m = x.mean((1, 2, 3), keepdim=True); con = 1 + 0.4 * (torch.rand(n, 1, 1, 1, device=DEV) - 0.5)
        x = (((x - m) * con + m) * gain).clamp(0, 1) ** gamma + 0.02 * torch.randn_like(x) * torch.rand(n, 1, 1, 1, device=DEV)
        x = x.clamp(0, 1)
    else:
        x = torch.nn.functional.interpolate(x, SIZE[tag], mode="bilinear", align_corners=False, antialias=True)
    return (x - MEAN.to(DEV)) / STD.to(DEV)

def image_rule():
    ws = np.zeros((len(X), 2), np.float32)
    for xb, st, ib in loader(X.i.values, bs=256): ws[ib.numpy()] = st.numpy()
    return (ws,)
t0 = time.time(); X["gate_ok"] = True
try:
    ws = cache_arrays("image_rule", len(X), image_rule)[0]
    X["gate_ok"] = (ws[:, 0] < 0.55) & (ws[:, 1] >= 6.0)
    print("image rule: stills that are a card or blank", int((~X.gate_ok).sum()), "of", len(X)); done("image rule", t0, removed=int((~X.gate_ok).sum()))
except Exception as e: fail("image rule", e)
LAB = np.isfinite(X.vmin.values) & X.gate_ok.values & MON            # stage A rows: sensor value, real picture, monitor stream

# %% [markdown]
# ## Models

# %%
class Net(torch.nn.Module):
    """Backbone -> tokens; attention pooling over the tokens plus the global feature -> congested logit,
    lowest speed / 70, occupancy score. `features` is the vector the stage B heads read."""
    def __init__(self, tag, h=128, p=0.2):
        super().__init__()
        self.tag = tag
        if tag == "dino":
            from transformers import AutoModel
            self.body = AutoModel.from_pretrained("facebook/dinov2-small"); d = 384; dg = 768
        else:
            m = torchvision.models.resnet18(weights="IMAGENET1K_V1")
            self.body = torch.nn.Sequential(m.conv1, m.bn1, m.relu, m.maxpool, m.layer1, m.layer2, m.layer3, m.layer4); d = 512; dg = 512
        self.tok = torch.nn.Sequential(torch.nn.Linear(d, h), torch.nn.GELU()); self.att = torch.nn.Linear(h, 1)
        self.glob = torch.nn.Sequential(torch.nn.Linear(dg, h), torch.nn.GELU()); self.drop = torch.nn.Dropout(p)
        self.out = torch.nn.Linear(2 * h, 3); self.dim = 2 * h

    def features(self, x):
        if self.tag == "dino":
            hs = self.body(pixel_values=x).last_hidden_state; g = torch.cat([hs[:, 0], hs[:, 1:].mean(1)], 1); t = hs[:, 1:]
        else:
            f = self.body(x); g = f.mean((2, 3)); t = f.flatten(2).transpose(1, 2)
        z = self.tok(self.drop(t)); w = torch.softmax(self.att(z), 1)
        return torch.cat([(w * z).sum(1), self.glob(self.drop(g))], 1)

    def forward(self, x):
        f = self.features(x); return self.out(self.drop(f)), f

def groups_of(net, lr_body, lr_head, body=None):
    body = list((body or net.body).parameters()); ids = {id(p) for p in body}
    return [{"params": body, "lr": lr_body}, {"params": [p for p in net.parameters() if id(p) not in ids], "lr": lr_head}]

LR_BODY = {"dino": 2e-5, "res": 1e-4}

def occ_scale(o): return (np.log10(np.clip(o, 0, 1) + 0.01) + 2.0) / 2.0

@torch.no_grad()
def predict(net, idx, tag):
    """-> outputs [n, 3] (logit, speed mph, occupancy score) and features [n, dim] for the stills idx."""
    net.eval(); out = np.zeros((len(X), 3), np.float32); feat = np.zeros((len(X), net.dim), np.float16)
    for xb, _, ib in loader(idx, bs=128 if not TINY else 16):
        with torch.autocast("cuda", dtype=torch.float16, enabled=AMP):
            o, f = net(prepare(xb, tag, False))
        o = o.float().cpu().numpy(); o[:, 1] *= 70.0; out[ib.numpy()] = o; feat[ib.numpy()] = f.float().cpu().numpy()
    return out[idx], feat[idx]

# %% [markdown]
# ## Stage A: fine-tune end to end on the sensor labels
# Training rows: stills of training cameras before the cut, with a sensor value, passing the image rule. One fifth of
# the training cameras is set aside to choose the epoch (early stopping); the test span is not read here.

# %%
def train_A(tag, cut, label):
    """Fine-tunes one backbone on stills before `cut` (unix seconds); returns the net at its best validation epoch.
    Resumes from WORK/stageA_<label>_<tag>.pt when that file is complete."""
    wp = WORK + "/stageA_%s_%s.pt" % (label, tag); net = Net(tag).to(DEV)
    if os.path.exists(wp + ".json"):
        net.load_state_dict(torch.load(wp, map_location=DEV)); v = json.load(open(wp + ".json"))
        METRICS.setdefault("stage_A_validation", {})["%s_%s" % (tag, label)] = v; print("[%s %s] resumed from %s, validation %.3f" % (tag, label, os.path.basename(wp), v["auc"]))
        return net
    m = (X.heldout_camera.values == 0) & (X.t.values >= K["T_LIVE"]) & (X.t.values < cut) & LAB
    T = X[m]; cams = np.array(sorted(T.k.unique())); rng = np.random.default_rng(SEED)
    val_cams = set(rng.permutation(cams)[: max(1, len(cams) // 5)].tolist())
    tr = T[~T.k.isin(val_cams)]; va = T[T.k.isin(val_cams)]
    y = torch.tensor(np.nan_to_num(X.cong.values, nan=0), dtype=torch.float32); my = torch.tensor(np.isfinite(X.cong.values))
    v = torch.tensor(np.clip(np.nan_to_num(X.vmin.values, nan=0) / 70.0, 0, 1.3), dtype=torch.float32); mv = torch.tensor(np.isfinite(X.vmin.values))
    oc = torch.tensor(occ_scale(np.nan_to_num(X.occmax.values, nan=0)), dtype=torch.float32); mo = torch.tensor(np.isfinite(X.occmax.values))
    pos = (tr.cong == 1).values; w = np.where(pos, 0.3 / max(pos.sum(), 1), 0.7 / max((~pos).sum(), 1))   # congested = 30% of a batch
    print("\n[%s %s] training stills %d (congested %d on %d cameras), validation stills %d (congested %d)" % (
        tag, label, len(tr), pos.sum(), tr[pos].k.nunique(), len(va), (va.cong == 1).sum()), flush=True)
    opt = torch.optim.AdamW(groups_of(net, LR_BODY[tag], 1e-3), weight_decay=0.05)
    n_step = EPOCHS_A * math.ceil(len(tr) / BATCH)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, [LR_BODY[tag], 1e-3], total_steps=n_step, pct_start=0.15)
    scaler = torch.amp.GradScaler("cuda", enabled=AMP); best = (-1, None, 0)
    for ep in range(EPOCHS_A):
        net.train(); t0 = time.time(); tot = 0.0; nb = 0
        sampler = torch.utils.data.WeightedRandomSampler(torch.tensor(w), len(tr), replacement=True)
        for xb, _, ib in loader(tr.i.values, sampler=sampler):
            with torch.autocast("cuda", dtype=torch.float16, enabled=AMP):
                o, _ = net(prepare(xb, tag, True))
            o = o.float(); yb, myb, vb, mvb, ob, mob = (a[ib].to(DEV) for a in (y, my, v, mv, oc, mo))
            l1 = torch.nn.functional.binary_cross_entropy_with_logits(o[:, 0], yb, reduction="none")
            l2 = torch.nn.functional.smooth_l1_loss(o[:, 1], vb, reduction="none", beta=0.1)
            l3 = torch.nn.functional.smooth_l1_loss(o[:, 2], ob, reduction="none", beta=0.1)
            loss = ((l1 * myb).sum() / myb.sum().clamp(min=1) + 2 * (l2 * mvb).sum() / mvb.sum().clamp(min=1)
                    + 2 * (l3 * mob).sum() / mob.sum().clamp(min=1))
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); scaler.step(opt); scaler.update()
            if nb < n_step - ep * math.ceil(len(tr) / BATCH): sched.step()
            tot += loss.item(); nb += 1
        pv, _ = predict(net, va.i.values, tag); c = va.cong.values; ok = np.isfinite(c)
        a = auc(c[ok] == 1, pv[ok, 0]); rho = spearmanr(pv[:, 1], va.vmin.values)[0] if len(va) > 3 else float("nan")
        score = a if a == a else (rho if rho == rho else 0.0)
        print("  epoch %d loss %.3f | validation cameras: AUC %.3f, speed rank correlation %.3f | %d s" % (ep + 1, tot / max(nb, 1), a, rho, time.time() - t0), flush=True)
        if score > best[0]: best = (score, {k: t.detach().cpu().clone() for k, t in net.state_dict().items()}, ep + 1)
    net.load_state_dict(best[1]); v = {"auc": float(best[0]), "epoch": best[2], "training_stills": int(len(tr)), "training_congested": int(pos.sum())}
    METRICS.setdefault("stage_A_validation", {})["%s_%s" % (tag, label)] = v
    torch.save(net.state_dict(), wp); json.dump(v, open(wp + ".json", "w"))
    print("  kept epoch", best[2], "validation %.3f" % best[0], flush=True)
    return net

PRED = {}; FEAT = {}
for tag in ("dino", "res"):
    t0 = time.time()
    try:
        net = train_A(tag, K["T_CUT_A"], "A")
        PRED[tag], FEAT[tag] = cache_arrays("pred_A_" + tag, len(X), lambda: predict(net, X.i.values, tag))
        del net; gc.collect(); done("stage A fine-tune " + tag, t0)
    except Exception as e: fail("stage A fine-tune " + tag, e)
BEST = max(PRED, key=lambda t: METRICS["stage_A_validation"]["%s_A" % t]["auc"]) if PRED else None
METRICS["chosen_backbone"] = BEST; save_metrics()
print("backbone chosen on the validation cameras:", BEST)

# %% [markdown]
# ## Stage A: the test
# Headline = held-out cameras in the test span. Second = training cameras in the test span. Baselines: time of day
# only, camera identity only (seen cameras), shuffled labels (a logistic head on the fine-tuned features fitted on
# permuted labels).

# %%
def stage_A_tables():
    trn = LAB & (X.heldout_camera.values == 0) & (X.span_A.values == "train")
    cells = {"held-out cameras, test span (HEADLINE)": LAB & (X.heldout_camera.values == 1) & (X.span_A.values == "test"),
             "training cameras, test span (seen cameras)": LAB & (X.heldout_camera.values == 0) & (X.span_A.values == "test"),
             "held-out cameras, training span (descriptive)": LAB & (X.heldout_camera.values == 1) & (X.span_A.values == "train")}
    y = X.cong.values.astype(float); cams = X.k.values; day = X.sun.values > 0
    h = ((X.t.values - K["DAY0"]) / 3600.0) % 24; TT = np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), np.nan_to_num(X.sun.values)], 1)
    ok = trn & np.isfinite(y); res = {}
    two = len(set(y[ok])) > 1
    t_only = LogisticRegression(class_weight="balanced").fit(TT[ok], y[ok]).decision_function(TT) if two else np.zeros(len(X))
    share = pd.Series(y[ok]).groupby(cams[ok]).mean(); c_only = share.reindex(cams).fillna(float(np.mean(y[ok])) if ok.any() else 0).values
    for tag in PRED:
        rows = []; s = PRED[tag][:, 0]
        f = FEAT[tag].astype(np.float32); mu, sd = f[ok].mean(0), f[ok].std(0) + 1e-6
        ys = np.random.default_rng(1).permutation(y[ok])
        shuf = LogisticRegression(C=0.1, class_weight="balanced", max_iter=300).fit((f[ok] - mu) / sd, ys).decision_function((f - mu) / sd) if two else np.zeros(len(X))
        for name, m in cells.items():
            for part, mm in (("all", m), ("day", m & day), ("night", m & ~day)):
                r = row_A(name + " | " + part, y[mm], s[mm], cams[mm])
                for bname, b in (("shuffled", shuf), ("time_only", t_only), ("camera_only", c_only)):
                    r["auc_" + bname] = auc(y[mm & np.isfinite(y)] == 1, b[mm & np.isfinite(y)])
                r["speed_rank_corr"] = float(spearmanr(PRED[tag][mm, 1], X.vmin.values[mm])[0]) if mm.sum() > 3 else float("nan")
                rows.append(r)
        show(rows, "STAGE A TEST, backbone %s (fine-tuned end to end)%s" % (tag, " <- chosen" if tag == BEST else "")); res[tag] = rows
    return res
t0 = time.time()
try: METRICS["stage_A_test"] = stage_A_tables(); done("stage A test tables", t0)
except Exception as e: fail("stage A test tables", e)

# %% [markdown]
# ## Pair head (did traffic get worse than 30 to 60 minutes before?) on the fine-tuned features

# %%
YW = np.full(len(X), np.nan)                              # pair label per still: 1 worse, 0 not worse, nan unclear / no reference
REFS = {}                                                 # still -> its reference stills (30 to 60 minutes before)
S_WORSE = np.full(len(X), np.nan)
def worse_labels():
    for k, g in X[LAB].sort_values(["k", "t"]).groupby("k"):
        t = g.t.values; ii = g.i.values; v = g.vmin.values
        for j in range(len(g)):
            m = (t >= t[j] - 3600) & (t <= t[j] - 1800)
            if not m.any(): continue
            drop = v[m].mean() - v[j]; REFS[int(ii[j])] = ii[m]
            YW[ii[j]] = 1.0 if (drop >= 15 and v[j] < 45) else (0.0 if drop < 5 else np.nan)

def pair_table(tag):
    """Logistic pair head on the fine-tuned outputs and feature differences. Returns the table rows and the score per still."""
    P = PRED[tag]; Fm = FEAT[tag].astype(np.float32); s_all = np.full(len(X), np.nan)
    if not REFS: return [], s_all
    i = np.array(sorted(REFS)); yl = YW[i]
    Z = np.stack([np.concatenate([P[a], P[REFS[a]].mean(0), P[a] - P[REFS[a]].mean(0), Fm[a] - Fm[REFS[a]].mean(0)]) for a in i])
    tr = (X.heldout_camera.values[i] == 0) & (X.span_A.values[i] == "train") & np.isfinite(yl)
    if tr.sum() < 20 or len(set(yl[tr])) < 2: print("pair head: too few training pairs"); return [], s_all
    mu, sd = Z[tr].mean(0), Z[tr].std(0) + 1e-6
    s = LogisticRegression(C=0.02, class_weight="balanced", max_iter=500).fit((Z[tr] - mu) / sd, yl[tr]).decision_function((Z - mu) / sd)
    s_all[i] = s; rows = []
    for name, m in (("held-out cameras, test span (HEADLINE)", (X.heldout_camera.values[i] == 1) & (X.span_A.values[i] == "test")),
                    ("training cameras, test span", (X.heldout_camera.values[i] == 0) & (X.span_A.values[i] == "test"))):
        r = row_A(name, yl[m], s[m], X.k.values[i][m]); r["auc_plain_logit_difference"] = auc(yl[m & np.isfinite(yl)] == 1, Z[m & np.isfinite(yl), 6]); rows.append(r)
    show(rows, "PAIR HEAD TEST (worse than 30-60 min before), backbone %s; 'congested' column = worse pairs" % tag)
    return rows, s_all
t0 = time.time()
try:
    worse_labels(); print("pairs with a reference:", len(REFS), "| worse", int(np.nansum(YW == 1)), "| not worse", int(np.nansum(YW == 0)))
    done("worse labels", t0)
except Exception as e: fail("worse labels", e)
t0 = time.time()
try:
    _rows, S_WORSE = pair_table(BEST); METRICS["pair_test"] = {BEST: _rows}; done("pair head", t0)
except Exception as e: fail("pair head", e)

# %% [markdown]
# ## Stage B: collision or not, fine-tuned from stage A
# The backbone starts from an "early copy" of stage A fitted only on stills before 14:00 Pacific, so that nothing has
# seen the stage B test span. Two confirmers are fitted and both are tested:
# 1. **features**: logistic regression on the early copy's outputs and feature differences (after against before);
# 2. **end to end**: the early copy fine-tuned as a two-still network (one after still, one before still).

# %%
SEQ = SEQ.reset_index(drop=True)
SEQ["a_i"] = [[ROW[k] for k in ks if k in ROW and X.gate_ok.values[ROW[k]]] for ks in SEQ.after]
SEQ["b_i"] = [[ROW[k] for k in ks if k in ROW and X.gate_ok.values[ROW[k]]] for ks in SEQ.before]
SQ = SEQ[(SEQ.a_i.str.len() > 0) & (SEQ.b_i.str.len() > 0)].reset_index(drop=True)
SQ["y"] = (SQ.label == "collision").astype(int)
trB = ((SQ.heldout_camera == 0) & (SQ.span == "train")).values
print("sequences with a usable after and before still:", len(SQ), "of", len(SEQ))
print(SQ.groupby(["cons", "label", "span", "heldout_camera"]).size().unstack(["span", "heldout_camera"]).fillna(0).astype(int).to_string())
print("training collisions", int(SQ.y[trB].sum()), "| other training sequences", int((1 - SQ.y[trB]).sum()))
PE = FE = ZB = S_FEAT = S_SHUF = S_E2E = None

class Pair(torch.nn.Module):
    def __init__(self, net):
        super().__init__(); self.net = net; d = net.dim
        self.head = torch.nn.Sequential(torch.nn.Dropout(0.3), torch.nn.Linear(3 * d + 1, 128), torch.nn.GELU(), torch.nn.Dropout(0.3), torch.nn.Linear(128, 1))
    def forward(self, xa, xb, flag):
        fa, fb = self.net.features(xa), self.net.features(xb)
        return self.head(torch.cat([fa, fb, fa - fb, flag[:, None]], 1))[:, 0]

def load_pair(ia, ib):
    xa = torch.stack([Stills([i])[0][0] for i in ia]); xb = torch.stack([Stills([i])[0][0] for i in ib]); return xa, xb

def train_B(early):
    wp = WORK + "/stageB_%s.pt" % BEST
    net = Net(BEST).to(DEV); net.load_state_dict(early.state_dict()); model = Pair(net).to(DEV)
    if os.path.exists(wp + ".json"): model.load_state_dict(torch.load(wp, map_location=DEV)); print("stage B resumed from", os.path.basename(wp)); return model
    opt = torch.optim.AdamW(groups_of(model, LR_BODY[BEST] / 2, 5e-4, net.body), weight_decay=0.05)
    scaler = torch.amp.GradScaler("cuda", enabled=AMP); rng = np.random.default_rng(SEED)
    tr = SQ[trB]; pos = tr[tr.y == 1]; neg = tr[tr.y == 0]
    n_epoch = 2 * len(pos) * 3                                # per epoch: each collision 3 times, as many others
    for ep in range(EPOCHS_B):
        model.train(); t0 = time.time(); tot = 0.0; nb = 0
        pick = pd.concat([pos.sample(n_epoch // 2, replace=True, random_state=int(rng.integers(1e9))),
                          neg.sample(n_epoch // 2, replace=True, random_state=int(rng.integers(1e9)))]).sample(frac=1, random_state=int(rng.integers(1e9)))
        for a in range(0, len(pick), BATCH // 2):
            g = pick.iloc[a:a + BATCH // 2]
            xa, xb = load_pair([int(rng.choice(v)) for v in g.a_i], [int(rng.choice(v)) for v in g.b_i])
            with torch.autocast("cuda", dtype=torch.float16, enabled=AMP):
                o = model(prepare(xa, BEST, True), prepare(xb, BEST, True), torch.tensor((g.cons == "B1").values, dtype=torch.float32, device=DEV))
            loss = torch.nn.functional.binary_cross_entropy_with_logits(o.float(), torch.tensor(g.y.values, dtype=torch.float32, device=DEV))
            opt.zero_grad(set_to_none=True); scaler.scale(loss).backward(); scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); scaler.step(opt); scaler.update(); tot += loss.item(); nb += 1
        print("  stage B epoch %d loss %.3f | %d s" % (ep + 1, tot / max(nb, 1), time.time() - t0), flush=True)
    torch.save(model.state_dict(), wp); json.dump({"epochs": EPOCHS_B}, open(wp + ".json", "w"))
    return model

@torch.no_grad()
def score_B(model):
    """Mean logit over up to 3 after stills x 2 before stills of each sequence."""
    model.eval(); out = np.zeros(len(SQ), np.float32)
    for j, r in enumerate(SQ.itertuples()):
        ia = [i for i in r.a_i[:3] for _ in r.b_i[-2:]]; ib = [i for _ in r.a_i[:3] for i in r.b_i[-2:]]
        xa, xb = load_pair(ia, ib)
        with torch.autocast("cuda", dtype=torch.float16, enabled=AMP):
            o = model(prepare(xa, BEST, False), prepare(xb, BEST, False), torch.full((len(ia),), float(r.cons == "B1"), device=DEV))
        out[j] = float(o.float().mean())
    return (out,)

EARLY = None; t0 = time.time()
try:
    EARLY = train_A(BEST, K["T_CUT_B"], "early")
    PE, FE = cache_arrays("pred_early_" + BEST, len(X), lambda: predict(EARLY, X.i.values, BEST)); done("stage A early copy", t0)
except Exception as e: fail("stage A early copy", e)
t0 = time.time()
try:
    Z = []
    for r in SQ.itertuples():
        a, b = PE[r.a_i], PE[r.b_i]; fa, fb = FE[r.a_i].astype(np.float32).mean(0), FE[r.b_i].astype(np.float32).mean(0)
        Z.append(np.concatenate([[a[:, 0].mean(), a[:, 0].max(), b[:, 0].mean(), a[:, 0].mean() - b[:, 0].mean(), a[:, 1].mean() - b[:, 1].mean(),
                                  a[:, 2].mean() - b[:, 2].mean(), r.sun, float(r.cons == "B1")], fa - fb]))
    ZB = np.stack(Z); mu, sd = ZB[trB].mean(0), ZB[trB].std(0) + 1e-6
    S_FEAT = LogisticRegression(C=0.01, class_weight="balanced", max_iter=1000).fit((ZB[trB] - mu) / sd, SQ.y.values[trB]).decision_function((ZB - mu) / sd)
    S_SHUF = LogisticRegression(C=0.01, class_weight="balanced", max_iter=1000).fit((ZB[trB] - mu) / sd, np.random.default_rng(2).permutation(SQ.y.values[trB])).decision_function((ZB - mu) / sd)
    done("stage B on features", t0)
except Exception as e: fail("stage B on features", e)
t0 = time.time()
try:
    S_E2E = cache_arrays("score_B_e2e", len(SQ), lambda: score_B(train_B(EARLY)))[0]; done("stage B end to end", t0)
except Exception as e: fail("stage B end to end", e)
EARLY = None; gc.collect()
if AMP: torch.cuda.empty_cache()

# %% [markdown]
# ## Stage B: the test
# Per construction (B1 collector sequences, B2 monitor sequences). Rule of the plan: fewer than 30 test collisions in
# the headline cell means "not settled", whatever the numbers.

# %%
def stage_B_tables():
    h = ((SQ.t0.values - K["DAY0"]) / 3600.0) % 24; TT = np.stack([np.sin(h / 24 * 2 * np.pi), np.cos(h / 24 * 2 * np.pi), SQ.sun.values], 1)
    t_only = LogisticRegression(class_weight="balanced").fit(TT[trB], SQ.y.values[trB]).decision_function(TT)
    scores = {"end_to_end": S_E2E, "features": S_FEAT, "shuffled": S_SHUF, "time_only": t_only, "stage_A_congested_only": None if ZB is None else ZB[:, 0]}
    scores = {k: v for k, v in scores.items() if v is not None}; rows = []
    for cons in ("B1", "B2"):
        for cname, cm in (("held-out cameras, test span (HEADLINE)", (SQ.heldout_camera == 1) & (SQ.span == "test")),
                          ("training cameras, test span (seen cameras)", (SQ.heldout_camera == 0) & (SQ.span == "test"))):
            for neg in ("twin", "hard"):
                m = (cm & (SQ.cons == cons) & SQ.label.isin(["collision", neg])).values
                y = SQ.y.values[m] == 1
                if m.sum() == 0 or (neg == "hard" and (~y).sum() == 0): continue
                for part, pm in (("all", np.ones(m.sum(), bool)), ("day", SQ.sun.values[m] > 0), ("night", SQ.sun.values[m] <= 0)):
                    if part != "all" and (y[pm].sum() == 0 or (~y[pm]).sum() == 0): continue
                    r = {"construction": cons, "cell": cname, "against": neg, "part": part, "collisions": int(y[pm].sum()), "others": int((~y[pm]).sum()),
                         "settled": bool(y[pm].sum() >= 30)}
                    for name, s in scores.items():
                        a, lo, hi = boot_auc(y[pm], s[m][pm], SQ.k.values[m][pm], NB)
                        r["auc_" + name] = a
                        if name in ("end_to_end", "features"): r["ci_" + name] = "%.2f-%.2f" % (lo, hi); r["flag10_" + name] = flagged_at(y[pm], s[m][pm], 0.10)
                    rows.append(r)
    show(rows, "STAGE B TEST (collision against quiet twin, and against congestion without incident = 'hard')")
    return rows
t0 = time.time()
try: METRICS["stage_B_test"] = stage_B_tables(); done("stage B test tables", t0)
except Exception as e: fail("stage B test tables", e)

# %% [markdown]
# ## Frozen encoders over each camera's sequence of stills: V-JEPA 2 and DINOv2 with one attentive probe
# A clip = the camera's last 8 stills (oldest first), 5 to 15 minutes apart. **This is not the video V-JEPA 2 was
# trained on** (frames a fraction of a second apart): two stills that fall in one tubelet are minutes apart, so
# any "motion" the encoder reads is a change of scene, not movement. The test asks whether its features and its
# predictor are useful anyway.
# - V-JEPA 2 ViT-L (`facebook/vjepa2-vitl-fpc64-256`, MIT, 1.3 GB), frozen, half precision, 256 x 256, 8 stills
#   = 4 tubelets; tokens pooled to 4 x 4 per tubelet and cached on disk.
# - **Surprise**: the encoder reads the first 6 stills alone, the predictor predicts the latents of the last 2, and
#   the score is the mean absolute distance to the latents the encoder gives for them in the full clip. (The
#   Hugging Face file holds one encoder; it serves as context and as target encoder.) Beside it, the plain latent
#   change between the last two tubelets, with no predictor, to see what the predictor adds.
# - Frozen DINOv2-B (`facebook/dinov2-base`, Apache-2.0) on each still, 4 x 5 pooled tokens, the same 8 stills,
#   the same probe.
# If V-JEPA 2 cannot be loaded or run, the error is recorded in `metrics.json` and the notebook goes on.

# %%
NCLIP = 8
SCORES = {}                                               # method -> {"A": per still, "W": per still, "B": per sequence}
if BEST is not None:
    SCORES["fine-tuned %s, one still (+ pair head; stage B end to end)" % BEST] = {k: v for k, v in (("A", PRED[BEST][:, 0]), ("W", S_WORSE), ("B", S_E2E)) if v is not None}
    if S_FEAT is not None: SCORES["fine-tuned %s, stage B by logistic on feature differences" % BEST] = {"B": S_FEAT}
for _t in PRED:
    if _t != BEST: SCORES["fine-tuned %s, one still" % _t] = {"A": PRED[_t][:, 0]}

# ---- clips: one per stage A still (the still and the 7 before it) and one per stage B sequence
_by = {k: (g.t.values, g.i.values) for k, g in X[MON].sort_values("t").groupby("k")}
def clip_for_still(i):
    t, ii = _by[X.k.values[i]]; j = int(np.searchsorted(t, X.t.values[i], side="right"))
    c = ii[max(0, j - NCLIP):j][t[max(0, j - NCLIP):j] >= X.t.values[i] - 7200]
    return np.concatenate([np.repeat(c[:1], NCLIP - len(c)), c]) if len(c) else np.repeat(i, NCLIP)
labA = LAB & (X.A_set.values | (X.span_A.values == "test"))
if TINY: labA &= (np.arange(len(X)) % 3 == 0)
MAX_A_CLIPS = 14000                                       # T4 time: beyond this, free-flow training stills are thinned at random (never test stills)
if labA.sum() > MAX_A_CLIPS:
    free_tr = np.nonzero(labA & (X.span_A.values == "train") & (X.cong.values == 0))[0]
    drop = np.random.default_rng(SEED).choice(free_tr, min(len(free_tr), int(labA.sum() - MAX_A_CLIPS)), replace=False); labA[drop] = False
    print("thinned", len(drop), "free-flow training stills for the clip encoders")
A_IDX = np.nonzero(labA)[0]
CLIPS = [clip_for_still(i) for i in A_IDX]
def clip_for_seq(r):
    ks = list(r.clip) if "clip" in SQ.columns and r.clip is not None and len(r.clip) else list(r.before) + list(r.after)
    c = np.array([ROW[k] for k in ks if k in ROW][-NCLIP:], dtype=np.int64)
    if len(c) == 0: c = np.array((list(r.b_i) + list(r.a_i))[-NCLIP:], dtype=np.int64)
    return np.concatenate([np.repeat(c[:1], NCLIP - len(c)), c])
SEQ_CLIP = np.arange(len(SQ)) + len(CLIPS); CLIPS += [clip_for_seq(r) for r in SQ.itertuples()]
CLIPS = np.stack(CLIPS); print("clips", len(CLIPS), "| stage A stills", len(A_IDX), "| sequences", len(SQ))

class ClipSet(torch.utils.data.Dataset):
    def __init__(self, ids): self.ids = np.asarray(ids)
    def __len__(self): return len(self.ids)
    def __getitem__(self, j):
        c = int(self.ids[j]); fr = []
        for i in CLIPS[c]:
            try: im = Image.open(DATA + "/" + X.path.values[i]).convert("RGB")
            except Exception: im = Image.new("RGB", (256, 256), (255, 255, 255))
            fr.append(np.asarray(im.resize((256, 256), Image.BILINEAR)).transpose(2, 0, 1))
        return torch.from_numpy(np.stack(fr)), c

class Probe(torch.nn.Module):
    """Attentive probe: tokens -> one learned query attends over them -> small head. The same for every encoder."""
    def __init__(self, d, n_tok, h=256):
        super().__init__()
        self.inorm = torch.nn.LayerNorm(d); self.proj = torch.nn.Linear(d, h); self.pos = torch.nn.Parameter(torch.zeros(1, n_tok, h))
        self.q = torch.nn.Parameter(torch.randn(1, 1, h) * 0.02); self.attn = torch.nn.MultiheadAttention(h, 4, dropout=0.1, batch_first=True)
        self.head = torch.nn.Sequential(torch.nn.LayerNorm(h), torch.nn.Linear(h, h), torch.nn.GELU(), torch.nn.Dropout(0.2), torch.nn.Linear(h, 1))
    def forward(self, t):
        z = self.proj(self.inorm(t)) + self.pos; o, _ = self.attn(self.q.expand(len(z), -1, -1), z, z)
        return self.head(o[:, 0])[:, 0]

def fit_probe(get, d, n_tok, items, y, cams, train, weight=None, name=""):
    """get(array of clip numbers) -> float tensor [n, n_tok, d]. items: clip number of every item to score;
    y in {0, 1, nan}; train: bool mask over items. One fifth of the training cameras chooses the epoch.
    Returns a score per item (nan when the probe could not be fitted)."""
    out = np.full(len(items), np.nan); ok = train & np.isfinite(y)
    if ok.sum() < 20 or len(set(y[ok])) < 2: print("  probe %s: too few training items" % name); return out
    tc = np.array(sorted(set(cams[ok]))); rng = np.random.default_rng(SEED); vc = set(rng.permutation(tc)[: max(1, len(tc) // 5)].tolist())
    va = ok & np.isin(cams, list(vc)); tr = ok & ~va
    if len(set(y[tr])) < 2: tr = ok
    w = np.ones(len(items)) if weight is None else weight
    p = w * np.where(y == 1, 0.5 / max((w * (y == 1))[tr].sum(), 1e-9), 0.5 / max((w * (y == 0))[tr].sum(), 1e-9)); p = np.where(tr, p, 0); p = p / p.sum()
    net = Probe(d, n_tok).to(DEV); opt = torch.optim.AdamW(net.parameters(), lr=3e-4, weight_decay=0.05)
    n_ep = 2 if TINY else 12; n_it = max(8, int(min(tr.sum(), 6000)) // 64); best = (-1, None)
    def score(idx):
        net.eval(); s = []
        with torch.no_grad():
            for a in range(0, len(idx), 256): s.append(net(get(items[idx[a:a + 256]]).to(DEV).float()).cpu().numpy())
        return np.concatenate(s) if s else np.zeros(0)
    for ep in range(n_ep):
        net.train()
        for _ in range(n_it):
            b = rng.choice(len(items), 64, p=p)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(net(get(items[b]).to(DEV).float()), torch.tensor(y[b], dtype=torch.float32, device=DEV))
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step()
        vi = np.nonzero(va)[0]; a = auc(y[vi] == 1, score(vi)) if len(vi) else float("nan"); a = a if a == a else ep * 1e-6
        if a > best[0]: best = (a, {k: v.detach().clone() for k, v in net.state_dict().items()})
    net.load_state_dict(best[1]); out[:] = score(np.arange(len(items)))
    print("  probe %s: training items %d (positives %d), validation AUC %.3f" % (name, tr.sum(), (y[tr] == 1).sum(), best[0]), flush=True)
    return out

def probe_all(get, d, n_tok, name):
    """The three probes of one encoder -> scores for stage A (per still), worse (per still), stage B (per sequence).
    Each probe has its own guard, so one failing does not lose the others."""
    sc = {}; trA = (X.heldout_camera.values[A_IDX] == 0) & (X.span_A.values[A_IDX] == "train"); itA = np.arange(len(A_IDX))
    for key, y in (("A", X.cong.values[A_IDX].astype(float)), ("W", YW[A_IDX])):
        try:
            s = np.full(len(X), np.nan); s[A_IDX] = fit_probe(get, d, n_tok, itA, y, X.k.values[A_IDX], trA, name=name + (" congested" if key == "A" else " worse")); sc[key] = s
        except Exception as e: fail("probe %s %s" % (name, key), e)
    try:
        yb = SQ.y.values.astype(float); wb = np.ones(len(SQ))
        for c in ("B1", "B2"):
            for v in (0, 1):
                m = ((SQ.cons == c) & (SQ.y == v)).values & trB
                if m.any(): wb[m] = 1.0 / m.sum()
        sc["B"] = fit_probe(get, d, n_tok, SEQ_CLIP, yb, SQ.k.values, trB, weight=wb, name=name + " collision")
    except Exception as e: fail("probe %s B" % name, e)
    return sc

# %%
# ---- V-JEPA 2: features, surprise, probes. Resumable: tokens and scores are written per batch; a rerun skips finished clips.
VJ_OK = False; t0 = time.time()
try:
    if TINY:                                              # random small model: checks the code path, not the weights
        from transformers import VJEPA2Config, VJEPA2Model
        VM = VJEPA2Model(VJEPA2Config(hidden_size=64, num_hidden_layers=2, num_attention_heads=4, pred_hidden_size=48, pred_num_hidden_layers=2,
                                      pred_num_attention_heads=4, frames_per_clip=8, crop_size=256, patch_size=16, tubelet_size=2))
    else:
        from transformers import AutoModel
        VM = AutoModel.from_pretrained("facebook/vjepa2-vitl-fpc64-256", torch_dtype=HALF)
    VM = VM.to(DEV).eval(); DV = VM.config.hidden_size; NT = (NCLIP // 2) * 16
    tp, sp = WORK + "/vjepa_tokens.npy", WORK + "/vjepa_scores.npy"
    fresh = not (os.path.exists(tp) and os.path.exists(sp) and np.load(sp).shape == (len(CLIPS), 3))
    FV = np.lib.format.open_memmap(tp, mode="w+" if fresh else "r+", dtype=np.float16, shape=(len(CLIPS), NT, DV))
    SC = np.full((len(CLIPS), 3), np.nan, np.float32) if fresh else np.load(sp)          # surprise, plain change, done flag
    todo = np.nonzero(~(SC[:, 2] == 1))[0]; print("V-JEPA 2: clips to encode", len(todo), "of", len(CLIPS), flush=True)
    dl = torch.utils.data.DataLoader(ClipSet(todo), batch_size=4 if TINY else 16, num_workers=0 if TINY else 2)
    with torch.no_grad():
        for nb_, (xb, cb) in enumerate(dl):
            x = ((xb.to(DEV).float() / 255.0 - MEAN.to(DEV)) / STD.to(DEV)).to(HALF)          # [B, 8, 3, 256, 256]
            full = VM.encoder(pixel_values_videos=x).last_hidden_state                       # [B, 4 * 256, D]
            ctx = VM.encoder(pixel_values_videos=x[:, :6]).last_hidden_state                 # first 6 stills alone
            B_, nc = ctx.shape[0], ctx.shape[1]; nt = full.shape[1] - nc
            cm = torch.arange(nc, device=DEV)[None].repeat(B_, 1); tm = torch.arange(nc, nc + nt, device=DEV)[None].repeat(B_, 1)
            pred = VM.predictor(encoder_hidden_states=ctx, context_mask=[cm], target_mask=[tm]).last_hidden_state
            cb = cb.numpy()
            SC[cb, 0] = (pred.float() - full[:, nc:].float()).abs().mean((1, 2)).cpu().numpy()
            SC[cb, 1] = (full[:, nc:].float() - full[:, nc - nt:nc].float()).abs().mean((1, 2)).cpu().numpy()
            tk = full.float().reshape(B_, NCLIP // 2, 16, 16, DV).permute(0, 1, 4, 2, 3).reshape(-1, DV, 16, 16)
            tk = torch.nn.functional.adaptive_avg_pool2d(tk, 4).reshape(B_, NCLIP // 2, DV, 16).permute(0, 1, 3, 2).reshape(B_, NT, DV)
            FV[cb] = tk.cpu().numpy().astype(np.float16); SC[cb, 2] = 1
            if nb_ % 100 == 0:
                FV.flush(); np.save(sp, SC); print("  V-JEPA 2 batch %d of %d, %d s" % (nb_, len(dl), time.time() - t0), flush=True)
    FV.flush(); np.save(sp, SC); del VM; gc.collect()
    if AMP: torch.cuda.empty_cache()
    SUR, CHG = SC[:, 0], SC[:, 1]; VJ_OK = True
    done("V-JEPA 2 features and surprise", t0, clips=int(len(CLIPS)))
except Exception as e: fail("V-JEPA 2 features and surprise", e)

t0 = time.time()
try:
    if not VJ_OK: raise RuntimeError("no V-JEPA 2 features")
    SCORES["V-JEPA 2 ViT-L frozen, 8 stills, attentive probe"] = probe_all(lambda it: torch.from_numpy(FV[np.sort(it)][np.argsort(np.argsort(it))].astype(np.float32)), DV, NT, "V-JEPA 2")
    done("V-JEPA 2 probes", t0)
except Exception as e: fail("V-JEPA 2 probes", e)

t0 = time.time()
try:
    if not VJ_OK: raise RuntimeError("no V-JEPA 2 features")
    # surprise as an anomaly score: per camera (median and spread of its clips before the stage A cut, no labels), then per clock hour
    def normalise(v):
        z = np.full(len(X), np.nan); zs = np.full(len(SQ), np.nan); va = v[:len(A_IDX)]; cam = X.k.values[A_IDX]; early = X.t.values[A_IDX] < K["T_CUT_A"]
        stat = {}
        for k in np.unique(cam):
            m = (cam == k) & early & np.isfinite(va)
            if m.sum() >= 6: med = np.median(va[m]); stat[k] = (med, 1.4826 * np.median(np.abs(va[m] - med)) + 1e-6)
        za = np.array([(a - stat[k][0]) / stat[k][1] if k in stat else np.nan for a, k in zip(va, cam)])
        hr = ((X.t.values[A_IDX] - K["DAY0"]) // 3600).astype(int); hm = pd.Series(za).groupby(hr).median()
        z[A_IDX] = za - hm.reindex(hr).values
        hs = ((SQ.t0.values - K["DAY0"]) // 3600).astype(int)
        zs[:] = [((a - stat[k][0]) / stat[k][1] - (hm[h] if h in hm.index and hm[h] == hm[h] else 0.0)) if k in stat else np.nan for a, k, h in zip(v[SEQ_CLIP], SQ.k.values, hs)]
        return z, zs
    for nm, v in (("V-JEPA 2 surprise (predictor)", SUR), ("V-JEPA 2 plain latent change (no predictor)", CHG)):
        raw = np.full(len(X), np.nan); raw[A_IDX] = v[:len(A_IDX)]; z, zs = normalise(v)
        SCORES[nm + ", raw"] = {"A": raw, "W": raw, "B": v[SEQ_CLIP]}
        SCORES[nm + ", normalised per camera and hour"] = {"A": z, "W": z, "B": zs}
    done("V-JEPA 2 surprise scores", t0)
except Exception as e: fail("V-JEPA 2 surprise scores", e)

# %%
# ---- frozen DINOv2 on each still of the clips, the same probe
t0 = time.time()
try:
    from transformers import AutoModel
    used = np.unique(CLIPS); SROW = np.full(len(X), -1); SROW[used] = np.arange(len(used))
    DNAME = "facebook/dinov2-small" if TINY else "facebook/dinov2-base"
    def dino_tokens():
        DM = AutoModel.from_pretrained(DNAME).to(DEV).to(HALF).eval(); dd = DM.config.hidden_size; out = np.zeros((len(used), 20, dd), np.float16)
        with torch.no_grad():
            for xb, _, ib in loader(used, bs=16 if TINY else 128):
                h = DM(pixel_values=prepare(xb, "dino", False).to(HALF)).last_hidden_state[:, 1:].float()          # [B, 16 * 20, D]
                h = torch.nn.functional.adaptive_avg_pool2d(h.transpose(1, 2).reshape(len(h), dd, 16, 20), (4, 5)).flatten(2).transpose(1, 2)
                out[SROW[ib.numpy()]] = h.cpu().numpy().astype(np.float16)
        del DM; gc.collect()
        return (out,)
    FSm = cache_arrays("dinov2_frozen_tokens", len(used), dino_tokens)[0]; DD = FSm.shape[2]
    if AMP: torch.cuda.empty_cache()
    print("frozen DINOv2 tokens for %d stills, %d s" % (len(used), time.time() - t0), flush=True)
    SCORES["DINOv2-%s frozen, same 8 stills, same probe" % ("S" if TINY else "B")] = probe_all(
        lambda it: torch.from_numpy(FSm[SROW[CLIPS[it]].reshape(-1)].reshape(len(it), NCLIP * 20, DD).astype(np.float32)), DD, NCLIP * 20, "DINOv2 frozen")
    done("frozen DINOv2 with the same probe", t0)
except Exception as e: fail("frozen DINOv2 with the same probe", e)

# %% [markdown]
# ## Everything in one table (test span)
# Each cell: AUC (95% interval from a bootstrap over cameras) and n = positives / others. Columns: stage A congested
# against free; "worse than 30 to 60 minutes before"; stage B collision against quiet twin for the collector sequences
# (B1) and the monitor sequences (B2), and against congestion without incident (B2 hard). "held-out" = cameras never
# used to fit (the headline); "seen" = training cameras, later hours. A surprise score has no fitted part.
# Stage B cells with fewer than 30 collisions are not settled, whatever the AUC.

# %%
def one_table():
    labm = LAB & (X.span_A.values == "test")
    cellsX = (("held-out", labm & (X.heldout_camera.values == 1)), ("seen", labm & (X.heldout_camera.values == 0)))
    cellsS = (("held-out", ((SQ.heldout_camera == 1) & (SQ.span == "test")).values), ("seen", ((SQ.heldout_camera == 0) & (SQ.span == "test")).values))
    yA = X.cong.values.astype(float); rows = []; raw = []
    def cell(y, s, g):
        m = np.isfinite(y) & np.isfinite(s)
        if m.sum() == 0 or (y[m] == 1).sum() == 0 or (y[m] == 0).sum() == 0: return "-", None
        a, lo, hi = boot_auc(y[m] == 1, s[m], g[m], NB)
        return "%.2f (%.2f-%.2f) n=%d/%d" % (a, lo, hi, (y[m] == 1).sum(), (y[m] == 0).sum()), {"auc": a, "lo": lo, "hi": hi, "pos": int((y[m] == 1).sum()), "neg": int((y[m] == 0).sum())}
    for name, sc in SCORES.items():
        r = {"method": name}; rr = {"method": name}
        for cn, m in cellsX:
            for key, y, col in (("A", yA, "A congested"), ("W", YW, "A worse")):
                if key in sc: r["%s, %s" % (col, cn)], rr["%s, %s" % (col, cn)] = cell(y[m], np.asarray(sc[key], float)[m], X.k.values[m])
        for cn, m in cellsS:
            for cons, neg, col in (("B1", "twin", "B1 collision v twin"), ("B2", "twin", "B2 collision v twin"), ("B2", "hard", "B2 collision v hard")):
                mm = m & (SQ.cons == cons).values & SQ.label.isin(["collision", neg]).values
                if "B" in sc: r["%s, %s" % (col, cn)], rr["%s, %s" % (col, cn)] = cell(SQ.y.values[mm].astype(float), np.asarray(sc["B"], float)[mm], SQ.k.values[mm])
        rows.append(r); raw.append(rr)
    T = pd.DataFrame(rows).fillna("")
    pd.set_option("display.width", 320); pd.set_option("display.max_colwidth", 80); pd.set_option("display.max_columns", 30)
    for part in (["method"] + [c for c in T.columns if c.startswith("A ")], ["method"] + [c for c in T.columns if c.startswith("B")]):
        if len(part) > 1: print("\nALL METHODS, TEST SPAN:", "stage A" if part[1].startswith("A") else "stage B"); print(T[part].to_string(index=False))
    T.to_csv(WORK + "/one_table.csv", index=False)
    return raw
t0 = time.time()
try: METRICS["one_table"] = one_table(); done("one table", t0)
except Exception as e: fail("one table", e)
METRICS["vjepa_ran"] = VJ_OK
METRICS["count_rule"] = "stage B cells with fewer than 30 collisions are not settled, whatever the AUC"
print("\nstages:", {k: ("ok" if v["ok"] else "FAILED: " + v["error"]) for k, v in METRICS["stages"].items()})

# %% [markdown]
# ## Save and download

# %%
try:
    P = X[["key", "k", "t", "source", "heldout_camera", "span_A", "span_B", "gate_ok", "vmin", "cong"]].copy()
    for tag in PRED:
        P["%s_logit" % tag], P["%s_speed" % tag], P["%s_occ" % tag] = PRED[tag][:, 0], PRED[tag][:, 1], PRED[tag][:, 2]
    if PE is not None: P["early_logit"], P["early_speed"], P["early_occ"] = PE[:, 0], PE[:, 1], PE[:, 2]
    P["worse_label"] = YW
    Q = SQ[["seq", "cons", "label", "k", "t0", "heldout_camera", "span", "sun"]].copy()
    METRICS["method_columns"] = {}
    for j, (nm, sc) in enumerate(SCORES.items()):             # every method's scores: m<j>_A, m<j>_W per still, m<j>_B per sequence
        METRICS["method_columns"]["m%d" % j] = nm
        if "A" in sc: P["m%d_A" % j] = np.asarray(sc["A"], float)
        if "W" in sc: P["m%d_W" % j] = np.asarray(sc["W"], float)
        if "B" in sc: Q["m%d_B" % j] = np.asarray(sc["B"], float)
    P.to_parquet(WORK + "/pred_stills.parquet", index=False); Q.to_parquet(WORK + "/pred_sequences.parquet", index=False)
    if FE is not None: np.save(WORK + "/features_early.npy", FE)
except Exception as e: fail("save predictions", e)
save_metrics()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(WORK)):
        if f.endswith((".pt", ".json", ".csv")) or f.startswith(("pred_", "features_early", "vjepa_scores")): z.write(WORK + "/" + f, f)
print("saved", OUT, round(os.path.getsize(OUT) / 1e6, 1), "MB")
try:
    from google.colab import files
    files.download(OUT)
except ImportError:
    print("not on Colab: no download")
