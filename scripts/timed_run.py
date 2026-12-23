#!/usr/bin/env python3
"""Run a command, redirect output to a log, and report wall time and peak RSS of the child."""
import resource, subprocess, sys, time
cmd, log = sys.argv[1:-1], sys.argv[-1]
t0 = time.time()
with open(log, "w") as f:
    rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
print(f"   wall={time.time() - t0:.1f}s  max_rss={ru.ru_maxrss / 1024:.1f}MB  log={log}")
sys.exit(rc)
