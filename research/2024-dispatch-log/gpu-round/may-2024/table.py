"""Prints the tables of results.md from results_sealed.json, validation.json and freeze.json of this folder
(the May 2024 run of ../xt_gpu3.py). Reads the stored numbers only; computes nothing new except the last block,
a straight-line reading of the stored curve points (false alarms per sensor per day, share found)."""
import json, os
H = os.path.dirname(os.path.abspath(__file__))
R = json.load(open(os.path.join(H, "results_sealed.json"), encoding="utf-8"))
F = json.load(open(os.path.join(H, "freeze.json"), encoding="utf-8"))
p = lambda x: "%.1f" % (100 * x)
print("opened", R["opened_at_utc"], "| frozen", F.get("frozen_at_utc", F.get("frozen_at", "?")), "| minutes %.0f" % R["minutes"])
print("collisions logged", R["n"]["collisions_logged"], "| in range", R["n"]["collisions_in_range"])
print("\n| model | level | found % (interval by day) | false alarms per sensor per day | November: found %, false alarms | no skill % | minus booster, points (interval) |")
print("|---|---|---|---|---|---|---|")
for m in ("booster", "network", "stack"):
    for lv in ("day", "week", "month"):
        o = R["levels"][m][lv]; c = o["col"]; s = o["setting"]
        mb = o.get("minus_booster")
        print("| %s | %s | %s (%s-%s) | %.3f | %s, %.3f | %s | %s |" % (
            m, lv, p(c["share"]), p(c["ci_day"][0]), p(c["ci_day"][1]), o["rates"]["fa_rate"], p(s["val_share"]), s["val_fa"], p(c["a2"]),
            "%+.1f (%+.1f to %+.1f)" % tuple(100 * x for x in mb) if mb else ""))
print("\n| model | tier | reached on November (precision there) | May events (per day) | May precision % (interval) | chance % | logged collisions matched % |")
print("|---|---|---|---|---|---|---|")
for m in ("booster", "network", "stack"):
    for t in ("any_90", "any_80", "collision_90"):
        o = R["tiers"][m][t]; s = o["setting"]; j = o["july"]      # the key is called "july" in the code; the month is May
        k = t.split("_")[0]
        print("| %s | %s | %s (%s) | %d (%.1f) | %s (%s-%s) | %s | %s |" % (m, t, "yes" if s["reached"] else "no", p(s["val_prec"]), j["events"], j["events_per_day"],
              p(j["prec_" + k]), p(j["ci_" + k][0]), p(j["ci_" + k][1]), p(j["chance_" + k]), "%.2f" % (100 * j["found_col_" + k])))
print("\nShare found read on each model's stored curve at the booster's false-alarm rates (straight line between the two nearest stored points; no interval):")
def at(curve, fa):
    pts = sorted((a, b) for a, b, _ in curve)
    for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
        if a0 <= fa <= a1:
            return b0 + (b1 - b0) * (fa - a0) / (a1 - a0)
for lv in ("day", "week", "month"):
    fa = R["levels"]["booster"][lv]["rates"]["fa_rate"]
    print("  %s level, %.3f per sensor per day: " % (lv, fa) + ", ".join("%s %s%%" % (m, p(at(R["curves"][m + "_levels"], fa))) for m in ("booster", "network", "stack")))
