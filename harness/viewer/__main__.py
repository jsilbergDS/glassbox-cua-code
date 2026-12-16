import argparse
from pathlib import Path

from harness.viewer import render_episode, render_run

ap = argparse.ArgumentParser(prog="python -m harness.viewer")
ap.add_argument("path", type=Path, help="runs/<run_id> or runs/<run_id>/<episode_id>")
ap.add_argument("-o", "--out", type=Path, help="output file (episode mode only)")
ap.add_argument("--embed", action="store_true", help="inline screenshots as data URIs")
a = ap.parse_args()
if (a.path / "trajectory.jsonl").exists():
    print(render_episode(a.path, a.out, embed=a.embed))
else:
    print(render_run(a.path, embed=a.embed))
