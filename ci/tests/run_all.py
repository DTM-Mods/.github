#!/usr/bin/env python3
"""Runs every offline test of this repository: each ci/tests/test_*.py as its own process. check.yml runs it.

    python ci/tests/run_all.py [FOLDER]

FOLDER defaults to ci/tests. Exit code 1 when any test file failed, 0 when all passed. The tests need Python 3.8+,
PyYAML, lupa and Pillow (check.yml installs them), git, bash and PowerShell (pwsh); they never use the network.
"""
import glob
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    folder = os.path.abspath(args[0] if args else os.path.dirname(os.path.abspath(__file__)))
    tests = sorted(glob.glob(os.path.join(folder, "test_*.py")))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    failed = []
    for path in tests:
        name = os.path.basename(path)
        print(f"===== {name}", flush=True)
        start = time.time()
        code = subprocess.call([sys.executable, path], cwd=folder, env=env)
        print(f"===== {name}: {'passed' if code == 0 else f'FAILED (exit {code})'} in {time.time() - start:.1f} s",
              flush=True)
        if code != 0:
            failed.append(name)
    print(f"\n{len(tests) - len(failed)} of {len(tests)} test file(s) passed"
          + (": failed " + ", ".join(failed) if failed else ""))
    return 1 if failed or not tests else 0


if __name__ == "__main__":
    sys.exit(main())
