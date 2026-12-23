"""Compares the changed Vulkan operations with the CPU, on one card, with llama.cpp's own test program.

usage: check_ops.py <build> <card 0|1> [seconds per operation, default 120]

Prints "failures=0" per operation when all is well. A test cut by the time limit is reported as partial, a crash as a failure."""
import os
import re
import subprocess
import sys
import time

from launch import EXE, ROOT
from sensors import CORE_LIMIT, Sensors, cool

OPS = ["MUL_MAT_ID", "MUL_MAT", "MUL_MAT_FUSION", "MOE_DOWN_SUM", "LIGHTNING_INDEXER"]


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    build, card, limit = sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 120
    exe = ROOT / "builds" / build / f"test-backend-ops{EXE}"
    env = dict(os.environ, GGML_VK_VISIBLE_DEVICES=card, GGML_VK_REPACK="all", TEST_ARG_EXTRA_BUFT="1", GGML_VK_SHADER_CACHE=(ROOT / "logs/shader-cache").as_posix())
    (ROOT / "logs").mkdir(exist_ok=True)
    cool()
    s, failures = Sensors(), 0
    for op in OPS:
        log = ROOT / "logs" / f"ops-{build}-{card}-{op}.log"
        cut = None
        with open(log, "w") as f:
            p, t0 = subprocess.Popen([str(exe), "test", "-b", "Vulkan0", "-o", op], stdout=f, stderr=f, env=env, cwd=exe.parent), time.time()
            while p.poll() is None:
                hot = any((v["temp"] or 0) >= CORE_LIMIT for v in s.read().values())
                if hot or time.time() - t0 > limit:
                    cut = "PARTIAL (heat)" if hot else "PARTIAL (time)"
                    p.kill()
                    p.wait()
                    break
                time.sleep(0.5)
        text = re.sub(r"\x1b\[[0-9;]*m", "", log.read_text(errors="replace"))
        bad = [x for x in text.splitlines() if "FAIL" in x or "ASSERT" in x]
        ended = "Backend Vulkan0" in text and p.returncode in (0, 1)
        if not cut and not ended:
            cut = f"CRASHED (code {p.returncode})"
            bad.append("see " + log.name)
        failures += len(bad)
        print(f"{op:18} {cut or 'complete':14} ok={len(re.findall(r': OK', text))} not supported={text.count('not supported')} failures={len(bad)}", *bad[:3], sep="\n   " if bad else "", flush=True)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
