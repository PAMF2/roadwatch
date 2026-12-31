# State (2026-12-31 00:10 local)

- Batches 1-4 run and journalled (49 experiments). `results.md` and `search_curve.png` built by
  `make_results.py` from `inbox/*.txt` and `results_notes.md`.
- Final run (sealed month, February 2024) started on Colab about 23:29: models frozen (see
  `inbox/final_partial.txt`); **sealed numbers not yet received**.
- To finish when `inbox/final.txt` exists (the full printed output of the final cell):
  1. `PYTHONIOENCODING=utf-8 python make_results.py` (adds the "Sealed month" table from the `AR_SEALED` lines);
  2. replace the paragraph "The sealed month" of `results_notes.md` by the three rows (bar, e51_days203_big,
     e43_stack_203d): M, shares with intervals, false-alarm rates obtained, difference to the bar with interval,
     event precision; rerun step 1; add the same to `journal.md`;
  3. unzip `/content/ar/final.zip` into `product/` and run `python product/ar_live.py`.
- Not run: batch 5 (`ar_runner_b5.py`, `AR_BATCH=5`); it must not be scored on February.
