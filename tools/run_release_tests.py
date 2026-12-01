"""Run non-GUI test modules independently, fail on timeout or test failure."""
from pathlib import Path
import subprocess, sys
ROOT=Path(__file__).resolve().parents[1]
for suite in sorted((ROOT/'tests').glob('test_*.py')):
    if suite.name=='test_ui.py': continue
    print(f'=== {suite.name} ===',flush=True)
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-p',suite.name,'-v'],cwd=ROOT,check=True,timeout=180)
