"""Checkpoint the 150k quad-SPI RTL replays and compare with software."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "build/full-xor-rtl"
REPORT = ROOT / "reports/shared-image-rtl-30k"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def run_entry(index, entry, identity):
    source = WORK / entry["file"]
    checkpoint = WORK / "checkpoints" / f"{index}.json"
    prediction = WORK / "checkpoints" / f"{index}.predictions"
    if checkpoint.exists():
        saved = json.loads(checkpoint.read_text())
        if saved["identity"] == identity and saved["input_sha256"] == entry["sha256"]:
            assert saved["matching_predictions"] == entry["episodes"]
            return saved
    assert sha256(source) == entry["sha256"]
    process = subprocess.run(
        [str(ROOT / "build/shared-native-fast/Vtop"), str(ROOT / "test/fixtures/shared64x8.bin"),
         str(source), str(prediction)], capture_output=True, text=True, check=True)
    summary = json.loads(process.stdout.strip().splitlines()[-1])
    assert summary["episodes"] == entry["episodes"]
    assert summary["exact_spikes"] and summary["exact_membranes"]
    actual = list(prediction.read_bytes())
    assert len(actual) == entry["episodes"]
    assert actual == entry["software"], ("Final prediction mismatch", index)
    report = dict(index=index, file=entry["file"], seed=entry["seed"], drop=entry["drop"],
                  episodes=entry["episodes"], identity=identity,
                  input_sha256=entry["sha256"], seconds=summary["seconds"],
                  matching_predictions=len(actual), steps=summary["steps"],
                  exact_spikes=True, exact_membranes=True,
                  rtl_correct=sum(a == b for a, b in zip(actual, entry["labels"], strict=True)),
                  software_correct=sum(a == b for a, b in zip(entry["software"], entry["labels"], strict=True)),
                  predictions_hex=bytes(actual).hex())
    atomic_json(checkpoint, report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=12)
    args = parser.parse_args()
    manifest_path = WORK / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert len(manifest["entries"]) == 600
    assert sum(e["episodes"] for e in manifest["entries"]) == 150000
    image = ROOT / "test/fixtures/shared64x8.bin"
    assert manifest["image_sha256"] == sha256(image)
    source_paths = [ROOT / p for p in
                    ("src/lif_update.v", "src/spiking_engine.v", "src/spi_ram.v",
                     "src/host_spi.v", "src/talos_spiking_core.v", "test/spi_sram_model.v",
                     "test/tb_spiking_system.v", "test/native/shared_image_replay.cpp",
                     "test/native/shared_image.vlt")]
    source_hashes = {str(path.relative_to(ROOT)): sha256(path) for path in source_paths}
    identity = sha256(ROOT / "build/shared-native-fast/Vtop") + sha256(image)
    (WORK / "checkpoints").mkdir(exist_ok=True)
    REPORT.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    reports = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_entries = {executor.submit(run_entry, i, entry, identity): i
                          for i, entry in enumerate(manifest["entries"])}
        for future in concurrent.futures.as_completed(future_entries):
            reports.append(future.result())
            progress = dict(completed_chunks=len(reports), total_chunks=600,
                            verified_episodes=sum(r["episodes"] for r in reports),
                            total_replays=150000, elapsed_seconds=time.monotonic() - start)
            atomic_json(WORK / "progress.json", progress)
            print(progress["completed_chunks"], "/600 chunks",
                  progress["verified_episodes"], "/150000 episodes", flush=True)
    assert {str(path.relative_to(ROOT)): sha256(path) for path in source_paths} == source_hashes
    by_rate = {}
    for rate in (0, .1, .25, .5, 1):
        entries = [r for r in reports if r["drop"] == rate]
        by_rate[str(rate)] = {key: sum(r[key] for r in entries) for key in
                             ("episodes", "rtl_correct", "software_correct", "matching_predictions", "steps")}
        assert by_rate[str(rate)]["episodes"] == 30000
    result = dict(image_sha256=sha256(image), manifest_sha256=sha256(manifest_path),
                  source_sha256=source_hashes, unique_xor_streams=30000, total_replays=150000,
                  core_clock_hz=40000000, memory_mode="quad SPI", cache_neurons=0,
                  total_steps=sum(r["steps"] for r in reports), exact_spikes=True, exact_membranes=True,
                  workers=args.workers, wall_seconds=time.monotonic() - start,
                  accuracy=by_rate, chunks=sorted(reports, key=lambda r: r["index"]))
    atomic_json(REPORT / "results.json", result)
    for rate, row in by_rate.items():
        print("Marker loss", rate, row, flush=True)


if __name__ == "__main__":
    main()
