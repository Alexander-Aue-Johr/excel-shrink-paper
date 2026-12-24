"""Independently bind all paired timing rows to closed receipts and exact assignments."""
import collections
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import time

ROOT = Path(__file__).parent


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    state = json.loads((ROOT / "benchmark-state.json").read_bytes())
    ledger = ROOT / "execution/timings.jsonl"
    assert state["status"] == "completed_full_paired_benchmark_pending_analysis"
    assert digest(ledger) == state["ledger_sha256"]
    spec = importlib.util.spec_from_file_location("paired_runner", ROOT / "run_benchmark.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    plan = json.loads((ROOT / "plan.json").read_bytes())
    runner.check_source(plan)
    rows = [json.loads(line) for line in ledger.open(encoding="utf-8")]
    keyed = {(row["corpus"], row["name"]): row for row in rows}
    assert len(keyed) == len(rows) == 40106
    checked_jobs = 0
    intervals = []
    counts = collections.Counter()
    with gzip.open(plan["cohort_shards"], "rt", encoding="utf-8") as source:
        for shard in map(json.loads, source):
            number = shard["shard"]
            expected_order = ["before", "after"] if number % 2 == 0 else ["after", "before"]
            for role in expected_order:
                job = ROOT / "execution/jobs" / f"{number:05}-{role}"
                report_path = job / "batch-report.json"
                receipt_path = job / "producer.receipt.json"
                report = json.loads(report_path.read_bytes())
                receipt = json.loads(receipt_path.read_bytes())
                assert type(receipt["returncode"]) is int and receipt["returncode"] == 0
                assert receipt["job_counters"]["active_processes"] == 0
                assert receipt["finished"] >= receipt["started"]
                intervals.append((receipt["started"], receipt["finished"]))
                assert report["summary"]["total"] == report["summary"]["processed"] == len(shard["rows"])
                assert all(report["summary"][key] == 0 for key in ("skipped", "failed", "preserved"))
                by_name = {Path(item["input"]).name: item for item in report["files"]}
                assert len(by_name) == len(shard["rows"])
                command = receipt["command"]
                expected_binary = ROOT / "target-before/release/deltasieve.exe" if role == "before" else Path(plan["after_binary"])
                assert Path(command[0]) == expected_binary and command[1] == "shrink"
                assert digest(expected_binary) == state["binary_sha256"][role]
                threads = "1" if shard["low_memory"] else "2"
                for flag, value in (("--rayon-threads", threads), ("--writer-workers", threads), ("--max-active-workbooks", "1"), ("--parallel-range-chunk-size", "16777216")):
                    assert command[command.index(flag) + 1] == value
                for item in shard["rows"]:
                    row = keyed[(item["corpus"], item["name"])]
                    assert row["original_sha256"] == item["original_sha256"]
                    assert row["order"] == expected_order and row["shard"] == number
                    measurement = row["measurements"][role]
                    actual = by_name.pop(item["name"])
                    assert actual["status"] == "processed"
                    assert actual["elapsed_ms"] == measurement["elapsed_ms"]
                    assert measurement["report_sha256"] == digest(report_path)
                    assert measurement["receipt_sha256"] == digest(receipt_path)
                    counts[role] += 1
                assert not by_name
                checked_jobs += 1
    assert counts == {"before": 40106, "after": 40106}
    intervals.sort()
    assert all(previous[1] <= current[0] for previous, current in zip(intervals, intervals[1:]))
    proof = dict(at=time.time(), status="all_paired_receipts_and_assignments_verified", workbooks=40106,
        jobs=checked_jobs, conversions=dict(counts), producer_intervals_do_not_overlap=True,
        ledger_sha256=digest(ledger), plan_sha256=digest(ROOT / "plan.json"), source_sha256=digest(Path(__file__)),
        limitations="Outputs were intentionally discarded after durable timing records. This audit verifies their recorded identities, not surviving output bytes or visual equality. One paired timing pass provides no confidence interval.")
    (ROOT / "receipt-audit-20261216-3730.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
    print(json.dumps(proof))


if __name__ == "__main__":
    main()
