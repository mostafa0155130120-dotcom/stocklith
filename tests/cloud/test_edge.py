"""Exercise staged legacy code in a child process with an isolated PostgreSQL schema."""

import subprocess, sys, os
from pathlib import Path


def test_edge(tmp_path):
    root = Path(__file__).resolve().parents[2]
    subprocess.run([sys.executable, str(root / "scripts/build.py"), str(tmp_path)], check=True)
    subprocess.run(
        [sys.executable, str(Path(__file__).with_name("edge_lab.py")), str(tmp_path)],
        cwd=root,
        env=dict(os.environ, PYTHONPATH=str(root)),
        check=True,
    )
