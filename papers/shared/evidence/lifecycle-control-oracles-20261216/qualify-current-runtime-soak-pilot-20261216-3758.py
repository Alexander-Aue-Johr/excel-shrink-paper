"""Qualify current-runtime pilot closures and actual profile-use interval bounds."""
import datetime
import hashlib
import json
from pathlib import Path
import psutil
import time

BASE = Path(__file__).parent
ROOT = Path("I:/deltasieve-work/post-icde2027/current-registration-soak-pilot-20261216-3757")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def profile_intervals(case_root):
    intervals = []
    for path in (case_root / "comparison").glob("resident-*/session/metrics.json"):
        metrics = json.loads(path.read_bytes())
        client = metrics["clients"]["one"]
        assert metrics["profile_job_exit_confirmed"] is True
        assert client["closed"] is True and client["process_alive"] is False
        start = client["process_started_unix_ms"]
        end = metrics["cleanup_job_released_unix_ms"]
        assert type(start) is int and type(end) is int and start <= end
        intervals.append(dict(profile=client["webview2_user_data_folder"], excel_start_ms=start,
            browser_job_exit_confirmed_ms=end, metrics=str(path), metrics_sha256=digest(path)))
    return intervals


def main():
    state = json.loads((ROOT / "state.json").read_bytes())
    assert state["status"] == "pilot_completed" and state["completed"] == 3
    assert state["runtime_asset_revision"] == 179
    try:
        assert abs(psutil.Process(state["pid"]).create_time() - state["birth"]) > .01
    except psutil.NoSuchProcess:
        pass
    stage_path = BASE / "registration-sibling-runtime-candidate-20261214-3314.json"
    stage = json.loads(stage_path.read_bytes())
    assert digest(stage_path) == state["runtime_stage_sha256"]
    assert all(digest(Path(stage["runtime"]) / name) == sha for name, sha in stage["files"].items())
    binding = json.loads((ROOT / "binding.json").read_bytes())
    cases = {case["id"]: case for case in binding["cases"]}
    rows = [json.loads(line) for line in (ROOT / "completed.jsonl").open(encoding="utf-8")]
    assert len(rows) == 3
    identifiers = []
    controls = []
    for row in rows:
        root = Path(row["root"])
        report_path = root / "retained/report.json"
        report = json.loads(report_path.read_bytes())
        assert digest(report_path) == row["report_sha256"]
        for folder, field in ((root, "native_receipt_sha256"), (root / "retention", "retention_receipt_sha256")):
            path = folder / "native-control.receipt.json"
            receipt = json.loads(path.read_bytes())
            assert digest(path) == row[field]
            assert receipt["returncode"] == 0 and receipt["job_counters"]["active_processes"] == 0
        native = json.loads((root / "native-control.receipt.json").read_bytes())
        assert Path(native["command"][native["command"].index("-Binary") + 1]) == Path(stage["runtime"]) / "deltasieve.exe"
        case = cases[row["case_id"]]
        for role in ("original", "candidate"):
            assert digest(case[role]) == case[role + "_sha256"]
        assert report["portable_report"]["different_regions"] == row["different_regions"]
        assert not row["control_outcome"]["researcher_reviewed"] and not row["control_outcome"]["findings_cleared"]
        intervals = profile_intervals(root)
        assert len(intervals) == len(row["sessions"])
        for session in row["sessions"]:
            assert session["whole_job_exit_confirmed"]
            identifiers.extend([session["run_id"], session["document_id"]])
        controls.append(dict(case=row["case_id"], started=native["started"], finished=native["finished"], profiles=intervals))
    assert [len(row["sessions"]) for row in rows] == [1, 2, 2]
    assert len(identifiers) == len(set(identifiers)) == 10
    assert rows[0]["different_regions"] == 0 and rows[1]["different_regions"] > 0
    corpus_state_path = BASE / "visible-enron-current-normal-native-20261216-3751-state.json"
    corpus = json.loads(corpus_state_path.read_bytes())
    overlap_records = []
    for row in corpus["completed"]:
        root = Path(row["report"]).parent.parent
        path = root / "native-control.receipt.json"
        assert digest(path) == row["native_receipt_sha256"]
        native = json.loads(path.read_bytes())
        assert native["returncode"] == 0 and native["job_counters"]["active_processes"] == 0
        for control in controls:
            overlap = min(control["finished"], native["finished"]) - max(control["started"], native["started"])
            if overlap <= 0:
                continue
            peers = profile_intervals(root)
            shared = []
            for ours in control["profiles"]:
                for peer in peers:
                    if ours["profile"] != peer["profile"]:
                        continue
                    # Excel starts before its add-in browser; confirmed job exit
                    # occurs after all owned browser processes have ended.
                    assert min(ours["browser_job_exit_confirmed_ms"], peer["browser_job_exit_confirmed_ms"]) <= max(ours["excel_start_ms"], peer["excel_start_ms"])
                    shared.append(dict(pilot=ours, corpus=peer))
            overlap_records.append(dict(control=control["case"], corpus_case=row["id"], job_overlap_seconds=overlap, shared_profile_interval_proofs=shared, disjoint_profile_sets=not shared))
    assert overlap_records and any(row["disjoint_profile_sets"] for row in overlap_records)
    source = BASE / "paced-current-registration-oracle-soak-20261216-3756.py"
    assert digest(source) == state["source_sha256"]
    output = BASE / "current-runtime-soak-pilot-qualification-20261216-3758.json"
    assert not output.exists()
    proof = dict(at=time.time(), status="three_current_runtime_oracle_cycles_closed", pilot=str(ROOT),
        source=str(source), source_sha256=digest(source), runtime_stage_sha256=digest(stage_path), runtime_asset_revision=179,
        cycle_session_counts=[len(row["sessions"]) for row in rows], unique_runtime_document_ids=len(identifiers),
        pixel_counts=[row["different_regions"] for row in rows], actual_overlapping_corpus_jobs=overlap_records,
        bindings={str(path):digest(path) for path in (ROOT/"state.json", ROOT/"binding.json", ROOT/"completed.jsonl", stage_path, BASE/"current-runtime-soak-scope-bridge-20261216-3756.json")},
        source_auditor_sha256=digest(Path(__file__)), observed_48_hours=False, coverage_credit=False,
        scope="Fresh current-runtime48h admission only. Whole native commands can overlap after a browser job has closed: shared profile reuse is checked against conservative Excel-start/browser-job-exit bounds. Exact lease acquisition times are not inferred. Other simultaneous jobs used disjoint profiles. No old hours inherited; independent48h continuity and resource-growth audit still required.")
    output.write_text(json.dumps(proof,indent=2),encoding="utf-8")
    print(json.dumps(dict(status=proof["status"],sessions=5,overlapping_jobs=len(overlap_records))))


if __name__ == "__main__":
    main()
