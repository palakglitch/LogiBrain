"""Runs every automated test. Usage:  python run_tests.py"""
import subprocess
import sys

for n in range(1, 10):
    print(f"--- test_phase{n}.py ---", flush=True)
    if subprocess.run([sys.executable, f"test_phase{n}.py"]).returncode:
        sys.exit(f"test_phase{n}.py FAILED")
print("\nALL TESTS PASSED")
