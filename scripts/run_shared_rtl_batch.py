"""Replay a frozen episode batch in four independent quad-SPI RTL instances."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "reports/shared-image-rtl-batch"


def run_shard(index, fixture):
    directory = ROOT / "build/shared-rtl-shards" / str(index)
    directory.mkdir(parents=True, exist_ok=True)
    input_path = directory / "episodes.json"
    report_path = directory / "results.json"
    input_path.write_text(json.dumps(fixture, indent=2) + "\n")
    env = dict(os.environ, SIM="verilator", SHARED_EPISODES=str(input_path),
               SHARED_REPORT=str(report_path), SHARED_SHARD="_" + str(index))
    with (directory / "simulation.log").open("w") as log:
        subprocess.run([sys.executable, "-m", "pytest", "-s", "-q",
                        "test/test_shared_image_rtl.py"], cwd=ROOT, env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    report = json.loads(report_path.read_text())
    assert report["fixture_sha256"] == hashlib.sha256(input_path.read_bytes()).hexdigest()
    assert len(report["episodes"]) == len(fixture["episodes"])
    assert report["exact_spikes"] and report["exact_membranes"]
    print("Shard", index, "verified", len(report["episodes"]), "episodes", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shards", type=int, choices=range(1, 13), default=4)
    args = parser.parse_args()
    fixture_path = FOLDER / "episodes.json"
    fixture = json.loads(fixture_path.read_text())
    size = (len(fixture["episodes"]) + args.shards - 1) // args.shards
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.shards) as executor:
        futures = []
        for index in range(args.shards):
            shard = dict(fixture, episodes=fixture["episodes"][index * size:(index + 1) * size])
            futures.append(executor.submit(run_shard, index, shard))
        reports = [future.result() for future in futures]
    assert len({r["image_sha256"] for r in reports}) == 1
    assert len({r["clock_hz"] for r in reports}) == 1
    episodes = [episode for report in reports for episode in report["episodes"]]
    assert len(episodes) == len(fixture["episodes"])
    result = dict(image_sha256=reports[0]["image_sha256"],
                  fixture_sha256=hashlib.sha256(fixture_path.read_bytes()).hexdigest(),
                  clock_hz=reports[0]["clock_hz"], simulator="Verilator",
                  shards=args.shards, episodes=episodes, steps=sum(r["steps"] for r in reports),
                  exact_spikes=True, exact_membranes=True)
    (FOLDER / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Verified", len(episodes), "episodes and", result["steps"], "steps", flush=True)


if __name__ == "__main__":
    main()
