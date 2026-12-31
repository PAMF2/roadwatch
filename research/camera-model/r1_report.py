"""results.md, figure.png, examples.html from the saved test outputs (results/*.json, *.parquet). No model is run."""
import html, json, os, time
import numpy as np, pandas as pd
from common import *
from lib import wilson

R = HERE + "/results"
import sys
PRE = "dry" if "--dry" in sys.argv else "test"; PP = "dry_" if PRE == "dry" else ""; SUF = "_dry" if PRE == "dry" else ""
A = json.load(open(R + "/%s_A.json" % PRE)); Bq = json.load(open(R + "/%s_B.json" % PRE)); Cq = json.load(open(R + "/%s_C.json" % PRE))
RV = json.load(open(R + "/%s_reverse.json" % PRE)) if os.path.exists(R + "/%s_reverse.json" % PRE) else None
cvA = json.load(open(HERE + "/model/cvA_A.json")); cvB = json.load(open(HERE + "/model/cvB.json"))
PA = pd.read_parquet(R + "/%spred_A.parquet" % PP); PB = pd.read_parquet(R + "/%spred_B.parquet" % PP); EV = pd.read_parquet(R + "/%s_C_events.parquet" % PRE)
cams = pd.read_csv(CACHE + "/cams.csv"); CAMS_ALL = cameras()
D = pd.read_parquet(CACHE + "/stills.parquet")
tag = A["backbone_chosen"]
f3 = lambda x: "-" if x is None or x != x else "%.2f" % x
pc = lambda x: "-" if x is None or x != x else "%.0f%%" % (100 * x)
ci = lambda lo, hi: "-" if lo is None or lo != lo else "%.2f-%.2f" % (lo, hi)
L = []; W = L.append
SA = pd.DataFrame(A["single"]); main = SA[SA.backbone.str.startswith(tag)]
head = main[(main.cell.str.contains("HEADLINE")) & (main.part == "all")].iloc[0]
seen = main[(main.cell.str.contains("seen")) & (main.part == "all")].iloc[0]
RB = pd.DataFrame(Bq["rows"])
def brow(c, cell, against="twin", part="all"):
    r = RB[(RB.construction == c) & RB.cell.str.contains(cell) & (RB.against == against) & (RB.part == part)]
    return r.iloc[0] if len(r) else None
b1h, b1s, b2h, b2s = brow("B1", "HEADLINE"), brow("B1", "seen"), brow("B2", "HEADLINE"), brow("B2", "seen")
prod = Cq["sets"]["product"]

# ------------------------------------------------------------------ stage C verdict
def c_rows(setname, key, kind="confirmer"):
    d = Cq["sets"][setname].get(key); return d[kind] if d else []
verdict = "not reached"; best = None
for r in c_rows("product", "test | all cameras")[1:]:
    for what in ("collision", "incident"):
        p, n = r["precision_" + what], r["kept"]
        if n and p == p and p >= 0.9 and n >= 20:
            lo = r["ci_" + what][0]; verdict = "established" if lo >= 0.9 else "reached (interval still includes less than 90%)"; best = (r["camera_rule"], what, p, n, lo)
base_c = c_rows("product", "test | all cameras")[0] if c_rows("product", "test | all cameras") else None

W("# Camera model that confirms freeway incidents: results of 30 December 2026\n")
W("Written by `r1_report.py` at %s UTC from the saved test outputs. Plan and rules: `plan.md` (dated before the test span existed). "
  "The test span was scored once per stage with the files named in `frozen.json`.\n" % time.strftime("%Y-%m-%d %H:%M", time.gmtime()))
W("## Short answers\n")
W("- **Stage A, can one still tell congested from free?** Held-out cameras, later hours: AUC **%s** (95%% %s) on %d stills of %d cameras, %d congested stills on %d cameras. "
  "Seen cameras, later hours: AUC %s (%s). No-skill on the headline cell: shuffled labels %s, time of day %s, camera or route share %s, image statistics %s." % (
      f3(head.auc), ci(head.lo, head.hi), head.stills, head.cameras, head.congested, head.cameras_congested, f3(seen.auc), ci(seen.lo, seen.hi),
      f3(head.auc_shuffled), f3(head.auc_b_time), f3(head.auc_b_cam), f3(head.auc_b_stats)))
def bline(r, name):
    if r is None: return "- %s: no test sequences." % name
    return ("- **%s**: %d test collisions against %d twins: AUC %s (95%% %s); time of day only %s, 'congested' alone %s, shuffled %s. %s" % (
        name, r.collisions, r.others, f3(r.auc_score), ci(r.lo, r.hi), f3(r.auc_time_only), f3(r.auc_congested_only), f3(r.auc_shuffled),
        "Count rule met (30 or more)." if r.collisions >= 30 else "**Fewer than 30 test collisions: not settled by the plan's rule.**"))
W("- **Stage B, can stills before and after tell a logged collision from a calm moment?**")
W("  " + bline(b1h, "held-out cameras, collector sequences (headline)")); W("  " + bline(b1s, "seen cameras, collector sequences"))
W("  " + bline(b2h, "held-out cameras, monitor sequences")); W("  " + bline(b2s, "seen cameras, monitor sequences"))
if base_c:
    W("- **Stage C, does 'alarm AND camera confirms' reach 90%%?** **%s.** Sensor alarm events of the test span with a scored camera: %d; logged collision for %s, any incident for %s. %s" % (
        verdict[0].upper() + verdict[1:], base_c["kept"], pc(base_c["precision_collision"]), pc(base_c["precision_incident"]),
        ("Best pre-fixed rule: %s, %s precision %s on %d events (lower end %s)." % (best[0], best[1], pc(best[2]), best[3], pc(best[4]))) if best else
        "No pre-fixed camera threshold gave 90% on 20 or more kept events; the table below shows every threshold."))
W("")

# ------------------------------------------------------------------ data
W("## Data actually available\n")
lab = D[np.isfinite(D.vmin)]
W("- Stills: %d on %d monitored cameras (29 Dec 18:11 Pacific to 30 Dec 16:50, when the collection stopped; the planned freeze was 17:45). With a sensor value: %d on %d cameras; congested %d, free %d, unclear %d." % (
    len(D[D.t < T_FREEZE]), D.k.nunique(), len(lab[lab.t < T_FREEZE]), lab.k.nunique(), int((lab.cong == 1).sum()), int((lab.cong == 0).sum()), int(lab.cong.isna().sum())))
W("- Sensor labels exist only from 08:45 Pacific on 30 December (the live files). The archive file of 29 December was not published during the work, so the evening of 29 December has no label. "
  "**The collection stopped at about 16:50 Pacific, at sunset (low-consumption mode of the machine): the last still with a sensor value is from %s Pacific. No labelled night still exists, in training or in the test.**" % time.strftime("%H:%M", time.gmtime(lab.t.max() - 8 * 3600)))
W("- District 4 (86 of 335 cameras) reported 0% observed on every station from about 10:25 Pacific: its cameras have labels for 1.7 hours of the morning only and are absent from the test.")
W("- Cameras with a station within 1 km on the route that measured on half of the day's steps: %d of %d; held out: %d (%d with such a station)." % (
    int((cams.n_meas1 > 0).sum()), len(cams), int(cams.test_cam.sum()), int(((cams.n_meas1 > 0) & (cams.test_cam == 1)).sum())))
W("- Features were extracted for %d stage A stills (%d removed by the image rule: card or blank)." % (A["with_features"], A["image_rule_removed"]))
W("- Backbones: DINOv2 ViT-S/14 (`facebook/dinov2-small`, Apache-2.0, 88 MB, Hugging Face) and ResNet18 (`IMAGENET1K_V1`, torchvision, BSD-3-Clause, 45 MB), both frozen on CPU. "
  "Chosen on the camera-grouped cross-validation of the training span: **%s** with head `%s`.\n" % (tag, A["heads"][tag]))

# ------------------------------------------------------------------ stage A
W("## Stage A: congested or free from one still\n")
W("Cross-validation on the training span (5 folds by camera), the basis of every choice:\n")
W("| backbone / head | AUC (95%) | by fold |"); W("|---|---|---|")
for k, v in cvA.items():
    if isinstance(v, dict) and "by_fold" in v: W("| %s | %s (%s) | %s |" % (k, f3(v["auc"]), ci(v["lo"], v["hi"]), " ".join(f3(x) for x in v["by_fold"])))
W("")
W("Test (scored once). AUC with a 95% interval from a bootstrap over cameras; precision at recall 0.5 and 0.8 (threshold read on the same cell); base rate = share of congested stills.\n")
W("| cell | light | backbone | stills | congested | cameras (with congestion) | AUC (95%) | precision at recall 0.5 / 0.8 | base rate | speed rank corr. |"); W("|---|---|---|---|---|---|---|---|---|---|")
for r in SA.itertuples():
    W("| %s | %s | %s | %d | %d | %d (%d) | %s (%s) | %s / %s | %s | %s |" % (r.cell, r.part, r.backbone, r.stills, r.congested, r.cameras, r.cameras_congested, f3(r.auc), ci(r.lo, r.hi),
                                                                      pc(r.prec_r50), pc(r.prec_r80), pc(r.base_rate), f3(r.speed_rho)))
W("")
W("No-skill baselines and the thresholds fixed on the training span (chosen backbone):\n")
W("| cell | light | model AUC | shuffled labels | time of day | image statistics | camera share (seen) or route share | strict threshold: precision / recall | loose threshold: precision / recall |"); W("|---|---|---|---|---|---|---|---|---|")
for r in main.itertuples():
    W("| %s | %s | %s | %s | %s | %s | %s | %s / %s | %s / %s |" % (r.cell, r.part, f3(r.auc), f3(r.auc_shuffled), f3(r.auc_b_time), f3(r.auc_b_stats), f3(r.auc_b_cam),
                                                               pc(r.fixed_recall50_precision), pc(r.fixed_recall50_recall), pc(r.fixed_recall80_precision), pc(r.fixed_recall80_recall)))
W("")
if A.get("within_camera"):
    W("Within one camera (added to the plan before the test, after the training span showed it): the AUC of the score among one camera's own stills, for cameras with 4 or more congested and 4 or more free stills in the cell. "
      "It asks whether the score moves with that camera's traffic, leaving aside that cameras differ in how they look.\n")
    W("| cell | cameras | median | quarter to three-quarter | mean | share of cameras above 0.7 |"); W("|---|---|---|---|---|---|")
    for k, v in A["within_camera"].items(): W("| %s | %d | %s | %s-%s | %s | %s |" % (k, v["cameras"], f3(v["median"]), f3(v["q25"]), f3(v["q75"]), f3(v["mean"]), pc(v["share_above_0.7"])))
    W("")
W("### Pair: did traffic get worse than 30 to 60 minutes before?\n")
if A["pair"]:
    W("| cell | light | pairs | worse | cameras with a worse pair | AUC (95%) | plain difference of the congested score | precision at recall 0.5 | base rate |"); W("|---|---|---|---|---|---|---|---|---|")
    for r in A["pair"]:
        W("| %s | %s | %d | %d | %d | %s (%s) | %s | %s | %s |" % (r["cell"], r["part"], r["pairs"], r["worse"], r["cameras_worse"], f3(r["auc"]), ci(r["lo"], r["hi"]), f3(r["auc_logit_difference"]), pc(r["prec_r50"]), pc(r["base_rate"])))
    W("")
    W("Cross-validation of the pair head on the training span: `%s`\n" % json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in cvA.get("pair", {}).items()}))
W("### Usable view\n")
W("Rule from pixels: card or blank stills are removed (count above). Head: per-still ridge on the feature and image statistics, target = how well the camera's stills tracked the sensors' occupancy "
  "in training (out-of-fold rank correlation). A camera is called usable when its mean score is at or above the median training camera (threshold %s). Per camera: `cameras.csv`.\n" % f3(A["usable"].get("threshold")))
W("| cameras | n | rank corr. of usable score with the measured relation (95%) | usable cameras | median measured relation: usable / other | stage A AUC: usable / other cameras (congested stills) |"); W("|---|---|---|---|---|---|")
for k, v in A["usable"].items():
    if isinstance(v, dict):
        W("| %s | %d | %s (%s) | %d | %s / %s | %s (%d) / %s (%d) |" % (k, v["cameras"], f3(v["rank_corr_usable_vs_measured"]), ci(v["lo"], v["hi"]), v["cameras_usable"], f3(v["median_rho_occ_usable"]), f3(v["median_rho_occ_not"]),
                                                                  f3(v["auc_usable_cameras"]), v["congested_usable_cameras"], f3(v["auc_other_cameras"]), v["congested_other_cameras"]))
W("")

# ------------------------------------------------------------------ stage B
W("## Stage B: the incident confirmer\n")
W("Sequences used in the test (construction, label, held-out camera): `%s`. Model chosen on training sequences: `%s`. Training counts: `%s`.\n" % (Bq["sequences_used"], Bq["model"], cvB["counts"]))
W("Cross-validation on training sequences (5 folds by camera): " + "; ".join("%s: B1 %s, B2 %s, B2 against hard %s" % (k, f3(v["B1"][0]), f3(v["B2"][0]), f3(v["B2_hard"])) for k, v in cvB["cv"].items() if not k.startswith("input/")) + "\n")
W("B1 = collector sequences (collision within 500 m against quiet twin). B2 = the cameras' own streams (collision within 1 km on the camera's route against calm anchors; 'hard' = sensors congested, no incident logged within 3 km and 90 minutes).\n")
W("| construction | cell | against | light | collisions | others | AUC (95%) | shuffled | time of day | camera identity | 'congested' alone | 'worse' alone | model minus 'congested' (95%) | collisions flagged at 10% / 20% of others | count rule |"); W("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in RB.itertuples():
    W("| %s | %s | %s | %s | %d | %d | %s (%s) | %s | %s | %s | %s | %s | %s | %s / %s | %s |" % (
        r.construction, r.cell, r.against, r.part, r.collisions, r.others, f3(r.auc_score), ci(r.lo, r.hi), f3(r.auc_shuffled), f3(r.auc_time_only), f3(r.auc_camera_only),
        f3(r.auc_congested_only), f3(r.auc_worse_only), ci(r.minus_congested_only_lo, r.minus_congested_only_hi), pc(r.flag_at_10), pc(r.flag_at_20), "30 or more" if r.collisions >= 30 else "**under 30: not settled**"))
W("")

# ------------------------------------------------------------------ stage C
W("## Stage C: sensor alarm AND camera confirms\n")
W("Truth by the live product's rule: an incident on the same route within 3 km, logged from 30 minutes before to 60 after the alarm. Thresholds were fixed on the training span "
  "(the score that 50%, 80%, 90%, 95%, 98% of calm twins stay under). Intervals: Wilson 95%. Events younger than 60 minutes at the last read of the log are left out.\n")
for setname, title in (("product", "Alarms of the live product (`roadwatch/data/alarms.jsonl`)"), ("research", "Second alarm set (`../2026-crash-reports/alarms.jsonl`, model `noD_040712`)")):
    o = Cq["sets"][setname]
    W("### %s\n" % title)
    W("Events %d, closed %d, with a monitored camera on the route within 2 km %d, with a camera score %d.\n" % (o["events"], o["closed"], o["with_monitored_camera_within_2km"], o["with_camera_score"]))
    a0 = o["all_events_no_camera_needed"]
    for sp in ("train", "test"):
        if a0[sp]: r = a0[sp][0]; W("- every alarm event of the %s span, camera or not: %d events, collision %s, any incident %s" % (sp, r["kept"], pc(r["precision_collision"]), pc(r["precision_incident"])))
    W("")
    for key in o:
        if not (isinstance(o[key], dict) and "confirmer" in o[key]): continue
        if key.startswith("train") and "all cameras" not in key: continue
        W("**%s**%s\n" % (key, " (training span: thresholds come from here, descriptive only)" if key.startswith("train") else ""))
        W("| camera rule | events kept | with a logged collision | precision, collision (95%) | with any incident | precision, any incident (95%) |"); W("|---|---|---|---|---|---|")
        for kind in ("confirmer", "stage_A_congested"):
            for r in o[key].get(kind, []):
                if kind == "stage_A_congested" and r["camera_rule"].startswith("alarm alone"): continue
                W("| %s | %d | %d | %s (%s-%s) | %d | %s (%s-%s) |" % (r["camera_rule"], r["kept"], r["collision"], pc(r["precision_collision"]), pc(r["ci_collision"][0]), pc(r["ci_collision"][1]),
                                                                     r["any_incident"], pc(r["precision_incident"]), pc(r["ci_incident"][0]), pc(r["ci_incident"][1])))
        W("")
    for sp in ("train", "test"):
        if "auc | " + sp in o:
            a = o["auc | " + sp]; W("- %s span, ranking of alarm events by the camera score (n = %d): AUC for 'has a logged collision' %s (%s), for 'any incident' %s (%s); stage A 'congested' alone: %s and %s." % (
                sp, a["n"], f3(a["collision"][0]), ci(a["collision"][1], a["collision"][2]), f3(a["incident"][0]), ci(a["incident"][1], a["incident"][2]), f3(a["collision_by_stage_A_congested"]), f3(a["incident_by_stage_A_congested"])))
    W("")
W("**90%% rule of the plan** (90%% or more at a pre-fixed threshold on at least 20 kept test events; 'established' when the lower end of the interval is 90%% or more): **%s**.\n" % verdict)

if RV:
    W("## Reverse use: can the camera stand in for an estimated station?\n")
    W("Cameras whose stations within 1 km on the route are all estimates: %d of %d monitored; with no station at all within 1 km: %d. There is no truth at those places, so the check below uses cameras that have both a measuring and an estimated station within 1 km: "
      "truth = the measuring stations' label; compared = the camera's 'congested' and the estimated station's own value.\n" % (RV["cameras_with_only_estimated_stations_within_1km"], len(cams), RV["cameras_with_no_station_within_1km"]))
    W("| cell | stills | congested | cameras | AUC camera (95%) | AUC estimated station (95%) | camera minus estimate (95%) | camera, loose threshold: precision / recall | estimated station rule: precision / recall |"); W("|---|---|---|---|---|---|---|---|---|")
    for r in RV["rows"]:
        cl, es = r["camera_loose"], r["estimated_station_rule"]; dm = r["camera_minus_estimate_95"]
        W("| %s | %d | %d | %d | %s (%s) | %s (%s) | %s | %s / %s | %s / %s |" % (r["cell"], r["stills"], r["congested_by_measuring_stations"], r["cameras"], f3(r["auc_camera"][0]), ci(r["auc_camera"][1], r["auc_camera"][2]),
                                                                          f3(r["auc_estimated_station"][0]), ci(r["auc_estimated_station"][1], r["auc_estimated_station"][2]), ci(dm[0], dm[1]) if dm else "-",
                                                                          pc(cl["precision"]), pc(cl["recall"]), pc(es["precision"]), pc(es["recall"])))
    W("")
notes = HERE + "/results_notes.md"
if os.path.exists(notes): W(open(notes, encoding="utf-8").read())
open(HERE + "/results%s.md" % SUF, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")
print("results.md written,", len(L), "lines")

# ------------------------------------------------------------------ figure
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(2, 2, figsize=(13, 10))
def roc(y, s):
    o = np.argsort(-s); y = y[o]; return np.concatenate([[0], np.cumsum(~y) / max((~y).sum(), 1)]), np.concatenate([[0], np.cumsum(y) / max(y.sum(), 1)])
a = ax[0, 0]
for name, m, colr in (("held-out cameras, later hours", (PA.test_cam == 1) & ~PA.train_span, "C3"), ("seen cameras, later hours", (PA.test_cam == 0) & ~PA.train_span, "C0")):
    for tg, ls in (("dino", "-"), ("res", "--")):
        mm = m.values & np.isfinite(PA.cong.values) & np.isfinite(PA[tg + "_logit"].values)
        if mm.sum() and (PA.cong.values[mm] == 1).any():
            x, yv = roc(PA.cong.values[mm] == 1, PA[tg + "_logit"].values[mm]); a.plot(x, yv, ls, color=colr, label="%s, %s (AUC %.2f)" % (name, "DINOv2-S" if tg == "dino" else "ResNet18", auc(PA.cong.values[mm] == 1, PA[tg + "_logit"].values[mm])))
a.plot([0, 1], [0, 1], ":", color="grey"); a.set_xlabel("free stills flagged"); a.set_ylabel("congested stills flagged"); a.set_title("Stage A: congested or free from one still (test span)"); a.legend(fontsize=8)
a = ax[0, 1]
rows = main[main.cell.str.contains("test span")]; x = np.arange(len(rows)); lab = [("held-out" if "HEADLINE" in c else "seen") + "\n" + p + "\n(n=%d)" % n for c, p, n in zip(rows.cell, rows.part, rows.congested)]
a.bar(x - 0.3, rows.auc, 0.15, yerr=[np.nan_to_num(rows.auc - rows.lo), np.nan_to_num(rows.hi - rows.auc)], label="model", color="C3", capsize=2)
for j, (bn, nm) in enumerate((("auc_shuffled", "shuffled labels"), ("auc_b_time", "time of day"), ("auc_b_stats", "image statistics"), ("auc_b_cam", "camera / route share"))):
    a.bar(x - 0.15 + 0.15 * j, rows[bn], 0.15, label=nm, color=("C7", "C5", "C6", "C9")[j])
a.axhline(0.5, color="grey", ls=":"); a.set_xticks(x); a.set_xticklabels(lab, fontsize=7); a.set_ylim(0, 1); a.set_ylabel("AUC"); a.set_title("Stage A against no-skill baselines (n = congested stills)"); a.legend(fontsize=7, ncol=2)
a = ax[1, 0]
rb = RB[(RB.part == "all")]; x = np.arange(len(rb)); lab = ["%s %s\nvs %s\n(%d/%d)" % (c, "held-out" if "HEADLINE" in ce else "seen", ag, n1, n0) for c, ce, ag, n1, n0 in zip(rb.construction, rb.cell, rb.against, rb.collisions, rb.others)]
a.bar(x - 0.3, rb.auc_score, 0.2, yerr=[np.nan_to_num(rb.auc_score - rb.lo), np.nan_to_num(rb.hi - rb.auc_score)], color="C3", label="confirmer", capsize=2)
a.bar(x - 0.1, rb.auc_congested_only, 0.2, color="C1", label="'congested' alone"); a.bar(x + 0.1, rb.auc_time_only, 0.2, color="C7", label="time of day"); a.bar(x + 0.3, rb.auc_shuffled, 0.2, color="C8", label="shuffled")
a.axhline(0.5, color="grey", ls=":"); a.set_xticks(x); a.set_xticklabels(lab, fontsize=7); a.set_ylim(0, 1); a.set_ylabel("AUC"); a.set_title("Stage B: collision against twin / hard (collisions/others)"); a.legend(fontsize=7, ncol=2)
a = ax[1, 1]
rr = c_rows("product", "test | all cameras")
if rr:
    x = np.arange(len(rr))
    for off, what, colr in ((-0.2, "collision", "C3"), (0.2, "incident", "C0")):
        p = np.array([r["precision_" + what] for r in rr], float); lo = np.array([r["ci_" + what][0] for r in rr], float); hi = np.array([r["ci_" + what][1] for r in rr], float)
        a.bar(x + off, np.nan_to_num(p), 0.4, yerr=[np.nan_to_num(p - lo), np.nan_to_num(hi - p)], color=colr, capsize=2, label="logged " + ("collision" if what == "collision" else "incident of any type"))
    a.axhline(0.9, color="k", ls="--", lw=1); a.text(len(rr) - 0.6, 0.91, "90%", fontsize=8)
    a.set_xticks(x); a.set_xticklabels(["alarm alone" if i == 0 else r["camera_rule"].replace("confirmer score in the ", "").replace(" of calm twins", "") + "\n(n=%d)" % r["kept"] if i else "alarm alone\n(n=%d)" % r["kept"] for i, r in enumerate(rr)], fontsize=7)
    a.set_ylim(0, 1); a.set_ylabel("precision against the highway patrol log"); a.set_title("Stage C: alarm AND camera, test span (n = events kept)"); a.legend(fontsize=7)
fig.suptitle("Camera model, 30 December 2026: one day of data, test = later hours, held-out cameras where stated", fontsize=11)
fig.tight_layout(); fig.savefig(HERE + "/figure%s.png" % SUF, dpi=110); print("figure.png written")

# ------------------------------------------------------------------ examples.html (local, private)
I = pd.read_parquet(CACHE + "/incidents.parquet").set_index("id")
thr = Bq["thr"]
def img(key): return '<img src="file:///%s/%s" width="320" loading="lazy">' % (CAMS, key)
def pick(df, n, asc): return df.sort_values("score", ascending=asc).head(n)
T = PB[PB.cons.isin(["B1", "B2"])]
sel = [("Collision, camera scored it high (win)", pick(T[(T.label == "collision") & (T.test_cam == 1)], 2, False)),
       ("Collision, seen camera, scored high (win)", pick(T[(T.label == "collision") & (T.test_cam == 0)], 1, False)),
       ("Collision, camera scored it low (miss)", pick(T[(T.label == "collision") & (T.test_cam == 1)], 2, True)),
       ("Collision, seen camera, scored low (miss)", pick(T[(T.label == "collision") & (T.test_cam == 0)], 1, True)),
       ("Calm twin scored high (false confirmation)", pick(T[T.label == "twin"], 2, False)),
       ("Calm twin scored low (correct)", pick(T[T.label == "twin"], 1, True)),
       ("Congestion without incident scored high (false confirmation)", pick(T[T.label == "hard"], 1, False)),
       ("Congestion without incident scored low (correct)", pick(T[T.label == "hard"], 1, True))]
H = ["<html><head><meta charset='utf-8'><title>Camera model: test examples (private)</title><style>body{font-family:sans-serif;max-width:1100px;margin:20px auto}"
     ".c{border:1px solid #bbb;margin:14px 0;padding:10px}.g{color:#555;font-size:90%}td{vertical-align:top;padding:4px}</style></head><body>",
     "<h1>Camera model: real test cases</h1><p class='g'>PRIVATE. The pictures are loaded from this machine (<code>%s</code>) and must not be published. "
     "All cases are from the test span (after 14:00 Pacific, 30 Dec 2026); cases are picked by rule (highest and lowest scores per kind), not by hand. "
     "Thresholds of the confirmer score: top 20%% of calm twins = %.2f, top 10%% = %.2f, top 5%% = %.2f.</p>" % (CAMS, thr["top20"], thr["top10"], thr["top5"])]
n = 0
for title, df in sel:
    for r in df.itertuples():
        n += 1; c = CAMS_ALL[int(r.k)]; truth = r.label
        if r.label == "collision":
            iid = r.seq.split("/")[1]
            if iid in I.index: truth = "logged collision: %s, logged %s Pacific" % (I.type[iid], time.strftime("%H:%M", time.gmtime(I.t[iid] - 8 * 3600)))
        elif r.label == "twin": truth = "no incident logged nearby (calm twin)"
        else: truth = "sensors congested, no incident logged within 3 km and 90 minutes"
        H.append("<div class='c'><b>%d. %s</b><br><span class='g'>%s | camera %d, %s, %s | anchor %s Pacific | %s camera | construction %s</span>" % (
            n, html.escape(title), html.escape(truth), r.k, html.escape(c["name"]), "day" if r.sun > 0 else "night", time.strftime("%H:%M", time.gmtime(r.t0 - 8 * 3600)), "held-out" if r.test_cam else "seen", r.cons))
        H.append("<table><tr><td>before<br>%s</td><td>after<br>%s</td></tr></table>" % (" ".join(img(k) for k in r.before_keys.split(";")[-1:] if k), " ".join(img(k) for k in r.after_keys.split(";")[:2] if k)))
        H.append("<span class='g'>confirmer score <b>%.2f</b> (%s) | congested score after %.2f, before %.2f | worse %.2f | time-of-day baseline %.2f</span></div>" % (
            r.score, "above top 5%" if r.score >= thr["top5"] else "above top 10%" if r.score >= thr["top10"] else "above top 20%" if r.score >= thr["top20"] else "below every threshold",
            1 / (1 + np.exp(-r.x_cong_after_mean)), 1 / (1 + np.exp(-r.x_cong_before)), 1 / (1 + np.exp(-r.x_worse)), r.time_only))
# stage A cases: held-out cameras, test span
TA = PA[(PA.test_cam == 1) & ~PA.train_span & PA.cong.notna()]
for title, df in (("Stage A: congested by the sensors, camera says congested (win)", TA[TA.cong == 1].sort_values("logit", ascending=False).head(1)),
                  ("Stage A: congested by the sensors, camera says free (miss)", TA[TA.cong == 1].sort_values("logit").head(1)),
                  ("Stage A: free by the sensors, camera says congested (false)", TA[TA.cong == 0].sort_values("logit", ascending=False).head(1))):
    for r in df.itertuples():
        n += 1; c = CAMS_ALL[int(r.k)]
        H.append("<div class='c'><b>%d. %s</b><br><span class='g'>camera %d, %s | %s Pacific | sensors: lowest speed %.0f mph (%.0f%% of usual) | held-out camera</span><br>%s<br>"
                 "<span class='g'>congested score <b>%.2f</b>, estimated speed %.0f mph, usable score %.2f</span></div>" % (
                     n, html.escape(title), r.k, html.escape(c["name"]), time.strftime("%H:%M", time.gmtime(r.t - 8 * 3600)), r.vmin, 100 * r.rel, img(r.path), 1 / (1 + np.exp(-r.logit)), r.speed, r.usable))
H.append("</body></html>")
open(HERE + "/examples%s.html" % SUF, "w", encoding="utf-8", newline="\n").write("\n".join(H))
print("examples.html written,", n, "cases")
