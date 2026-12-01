"""Run every non-GUI suite in its own process and report all failures."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
failed = []
for suite in sorted((ROOT/'tests').glob('test_*.py')):
    if suite.name == 'test_ui.py':
        continue
    print(f'=== {suite.name} ===', flush=True)
    try:
        result = subprocess.run(
            [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', suite.name, '-v'],
            cwd=ROOT, timeout=180,
        )
    except subprocess.TimeoutExpired:
        failed.append(f'{suite.name} (timed out)')
    else:
        if result.returncode:
            failed.append(f'{suite.name} (exit {result.returncode})')
if failed:
    raise SystemExit('Regression suites failed: ' + ', '.join(failed))
