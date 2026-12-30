"""A long-lived worker: runs the job files work/jobs/<worker>_*.py one after another in one Python process.
(Starting Python and importing the libraries took 1 to 4 minutes on the shared machine, so jobs are not started
as new processes.) A job is plain Python, usually:  sys.argv = [...]; exec(open("05_fit.py").read())
Output goes to work/jobs/<job>.log; a finished job is renamed to <job>.done (or .failed).
  python worker.py A"""
import contextlib
import glob
import io
import os
import sys
import time
import traceback

import numpy as np
import pandas as pd
import numba
import sklearn.ensemble

import c26, ev26, f26, m17, fastpred          # noqa: E401

who = sys.argv[1]
JOBS = os.path.join(c26.WORK, "jobs")
print("worker", who, "ready", time.strftime("%H:%M:%S"), flush=True)
t_end = time.time() + 10 * 3600
while time.time() < t_end:
    jobs = sorted(glob.glob(os.path.join(JOBS, f"{who}_*.py")))
    if not jobs:
        if os.path.exists(os.path.join(JOBS, f"{who}.stop")):
            break
        time.sleep(3)
        continue
    job = jobs[0]
    code = open(job, encoding="utf-8").read()
    log = open(job[:-3] + ".log", "w", encoding="utf-8", newline="\n", buffering=1)
    t0 = time.time()
    ok = True
    for attempt in range(8):                  # the shared machine runs out of memory at times: wait and try again
        try:
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                exec(compile(code, job, "exec"), {"__name__": "__main__", "__file__": job})
            ok = True
            break
        except SystemExit as e:
            log.write(f"SystemExit {e}\n")
            ok = True
            break
        except MemoryError:
            ok = False
            log.write(f"MemoryError, attempt {attempt + 1}; waiting 30 s\n")
            import gc
            gc.collect()
            time.sleep(30)
        except BaseException:
            ok = False
            log.write(traceback.format_exc())
            break
    log.write(f"[{'done' if ok else 'FAILED'} in {time.time() - t0:.0f} s]\n")
    log.close()
    os.replace(job, job[:-3] + (".done" if ok else ".failed"))
    print("job", os.path.basename(job), "ok" if ok else "FAILED", round(time.time() - t0), "s", flush=True)
