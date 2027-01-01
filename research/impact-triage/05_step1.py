"""Step 1: the outcome and how concentrated it is in hindsight (plan section 2).

  python 05_step1.py [spans]      default FIT CHOOSE; TEST is added by 07_test.py after the freeze

Writes work/step1_<spans>.json and .md. Reads work/out_COL.parquet, out_ALL.parquet, out_COLP.parquet."""
import sys

import numpy as np
import pandas as pd

import meas
import tr

PCT = (5, 25, 50, 75, 90, 95, 99, 99.9)


def conc(y, day):
    W, nb = meas.weights(day)
    top, need = meas.curve_stats(y, meas.order_of(y), W, nb)
    return top, need, W, nb


def describe(O, label):
    """O: incidents that have the sensors, of one set and span."""
    r = {"label": label, "incidents": len(O), "days": int(O.day.nunique()), "per_day": len(O) / O.day.nunique()}
    y = O.D.values.astype(np.float64)
    top, need, W, nb = conc(y, O.day.values)
    Wd = W.astype(np.float64)
    r["total_net_delay_vehicle_hours_per_day"] = meas.triple((Wd @ y) / nb)
    r["mean_D"] = float(y.mean())
    r["percentiles_D"] = {str(p): float(np.percentile(y, p)) for p in PCT}
    r["share_negative"] = float((y < 0).mean())
    r["negative_mass_over_positive_mass"] = float(-y[y < 0].sum() / y[y > 0].sum())
    r["top_share"] = {f"{int(100 * f)}%": meas.triple(top[:, i]) for i, f in enumerate(meas.FRACS)}
    r["incidents_per_day_for"] = {f"{int(100 * c)}%": meas.triple(need[:, i]) for i, c in enumerate(meas.COVER)}
    for key, col in (("clipped_at_zero", None), ("not_split", "Du"), ("N2", "D2"), ("N10", "D10"), ("future_after_t+10", "F10")):
        v = np.maximum(y, 0) if col is None else O[col].values.astype(np.float64)
        t2, _, _, _ = conc(v, O.day.values)
        r["top_share_" + key] = {f"{int(100 * f)}%": meas.triple(t2[:, i]) for i, f in enumerate(meas.FRACS)}
        r["total_" + key] = float(v.sum() / nb)
    r["share_of_delay_in_shared_station_steps"] = meas.triple((Wd @ O.Dsh.values.astype(np.float64)) / (Wd @ O.Du.values.astype(np.float64)))
    r["double_counting_factor_not_split_over_split"] = float(O.Du.sum() / O.D.sum())
    q = O.qmax.values
    hasq = O.qnmax.values >= 1
    r["share_with_a_queue_in_3h"] = meas.triple((Wd @ hasq.astype(float)) / Wd.sum(1))
    r["max_queue_miles_percentiles_given_queue"] = {str(p): float(np.nanpercentile(q[hasq], p)) for p in (25, 50, 75, 90, 95, 99)}
    r["share_queue_two_or_more_stations"] = float((O.qnmax.values >= 2).mean())
    rec = O.rec.values
    early = rec > 0
    r["share_with_queue_in_first_hour"] = float(early.mean())
    r["minutes_to_usual_percentiles_given_queue_in_first_hour"] = {str(p): float(np.nanpercentile(rec[early], p)) for p in (25, 50, 75, 90)}
    r["share_not_recovered_in_3h_given_queue_in_first_hour"] = float((rec[early] >= 180).mean())
    r["mean_share_of_stretch_entering_outcome"] = float(O.covE.mean())
    r["share_with_merged_entries"] = float((O.n_all.values > 1).mean())
    return r


def placebo(O, Pl, span):
    a, b = tr.SPANS[span]
    T = O[(O.day >= a) & (O.day < b) & O.elig]
    P = Pl[Pl.id.isin(T.id.values) & Pl.elig]
    out = {"true_incidents": len(T), "placebo_incidents_with_sensors": len(P)}
    for nm, v in (("true", T.Du.values), ("placebo", P.Du.values)):
        out[nm] = {"mean": float(v.mean()), "median": float(np.median(v)), "p95": float(np.percentile(v, 95)),
                   "p99": float(np.percentile(v, 99)), "share_above_zero": float((v > 0).mean())}
    cut = float(np.percentile(T.Du.values, 95))
    out["placebo_share_above_the_true_95th_percentile"] = float((P.Du.values >= cut).mean())
    out["true_95th_percentile"] = cut
    return out


def md(R):
    L = []
    for r in R["sets"]:
        L.append(f"### {r['label']}\n")
        L.append(f"- incidents with sensors: {r['incidents']:,} on {r['days']} days ({r['per_day']:.0f} a day); net delay "
                 f"{r['total_net_delay_vehicle_hours_per_day'][0]:,.0f} vehicle-hours a day "
                 f"({r['total_net_delay_vehicle_hours_per_day'][1]:,.0f} to {r['total_net_delay_vehicle_hours_per_day'][2]:,.0f})")
        p = r["percentiles_D"]
        L.append(f"- D per incident (vehicle-hours): mean {r['mean_D']:.0f}; 5% {p['5']:.0f}, 25% {p['25']:.0f}, median {p['50']:.0f}, "
                 f"75% {p['75']:.0f}, 90% {p['90']:.0f}, 95% {p['95']:.0f}, 99% {p['99']:.0f}, 99.9% {p['99.9']:.0f}; "
                 f"{100 * r['share_negative']:.0f}% below zero; negative mass / positive mass {100 * r['negative_mass_over_positive_mass']:.0f}%")
        L.append("")
        L.append("| share of all net delay held by (hindsight) | top 1% | top 5% | top 10% |")
        L.append("|---|---|---|---|")
        for key, lab in (("top_share", "D, three hours, split, N = 5 (headline)"), ("top_share_future_after_t+10", "future delay after t + 10"),
                         ("top_share_clipped_at_zero", "negative values set to zero"), ("top_share_not_split", "not split between incidents"),
                         ("top_share_N2", "N = 2 miles"), ("top_share_N10", "N = 10 miles")):
            t = r[key]
            L.append(f"| {lab} | " + " | ".join(meas.fmt(*t[k]) for k in ("1%", "5%", "10%")) + " |")
        n = r["incidents_per_day_for"]
        L.append("")
        L.append(f"- with hindsight, {n['50%'][0]:.1f} incidents a day ({n['50%'][1]:.1f} to {n['50%'][2]:.1f}) hold 50% of the delay, "
                 f"{n['80%'][0]:.1f} ({n['80%'][1]:.1f} to {n['80%'][2]:.1f}) hold 80%")
        L.append(f"- delay in station-steps shared by two or more incidents: {meas.fmt(*r['share_of_delay_in_shared_station_steps'])}% of the "
                 f"not-split total; not split / split = {r['double_counting_factor_not_split_over_split']:.2f}; totals a day: N = 2 "
                 f"{r['total_N2']:,.0f}, N = 5 {r['total_net_delay_vehicle_hours_per_day'][0]:,.0f}, N = 10 {r['total_N10']:,.0f} vehicle-hours")
        qm = r["max_queue_miles_percentiles_given_queue"]
        L.append(f"- a queue (slow station at the scene) at some step of the three hours: {meas.fmt(*r['share_with_a_queue_in_3h'])}%; "
                 f"two or more slow stations in a row: {100 * r['share_queue_two_or_more_stations']:.0f}%; longest reach given a queue: "
                 f"median {qm['50']:.1f}, 75% {qm['75']:.1f}, 90% {qm['90']:.1f}, 99% {qm['99']:.1f} miles")
        rc = r["minutes_to_usual_percentiles_given_queue_in_first_hour"]
        L.append(f"- queue in the first hour: {100 * r['share_with_queue_in_first_hour']:.0f}%; of those, minutes until back to usual: "
                 f"25% {rc['25']:.0f}, median {rc['50']:.0f}, 75% {rc['75']:.0f}, 90% {rc['90']:.0f}; not back inside three hours "
                 f"{100 * r['share_not_recovered_in_3h_given_queue_in_first_hour']:.0f}%")
        L.append(f"- share of the stretch that enters the outcome (mean): {100 * r['mean_share_of_stretch_entering_outcome']:.0f}%; "
                 f"incidents with merged entries: {100 * r['share_with_merged_entries']:.0f}%")
        L.append("")
    for sp, p in R.get("placebo", {}).items():
        t, q = p["true"], p["placebo"]
        L.append(f"### Placebo, collisions, {sp} (three-hour delay not split)\n")
        L.append("| | incidents | mean | median | 95% | 99% | above zero |")
        L.append("|---|---|---|---|---|---|---|")
        L.append(f"| logged collisions | {p['true_incidents']:,} | {t['mean']:.0f} | {t['median']:.0f} | {t['p95']:.0f} | {t['p99']:.0f} | {100 * t['share_above_zero']:.0f}% |")
        L.append(f"| same place and clock 14 days away | {p['placebo_incidents_with_sensors']:,} | {q['mean']:.0f} | {q['median']:.0f} | {q['p95']:.0f} | {q['p99']:.0f} | {100 * q['share_above_zero']:.0f}% |")
        L.append(f"\n{100 * p['placebo_share_above_the_true_95th_percentile']:.1f}% of the placebo moments reach the true 95th percentile "
                 f"({p['true_95th_percentile']:.0f} vehicle-hours), where 5% of the logged collisions do.\n")
    return "\n".join(L) + "\n"


def main():
    spans = sys.argv[1:] or ["FIT", "CHOOSE"]
    R = {"sets": [], "placebo": {}}
    for name in ("COL", "ALL"):
        O = pd.read_parquet(f"{tr.WORK}/out_{name}.parquet")
        for sp in spans:
            a, b = tr.SPANS[sp]
            R["sets"].append(describe(O[(O.day >= a) & (O.day < b) & O.elig],
                                      f"{'Collisions' if name == 'COL' else 'All incident types'}, {sp}"))
            print(R["sets"][-1]["label"], R["sets"][-1]["top_share"], flush=True)
    O, Pl = pd.read_parquet(f"{tr.WORK}/out_COL.parquet"), pd.read_parquet(f"{tr.WORK}/out_COLP.parquet")
    for sp in spans:
        R["placebo"][sp] = placebo(O, Pl, sp)
    tag = "_".join(spans)
    tr.write_json(f"{tr.WORK}/step1_{tag}.json", R)
    tr.write_text(f"{tr.WORK}/step1_{tag}.md", md(R))
    print(md(R))


if __name__ == "__main__":
    main()
