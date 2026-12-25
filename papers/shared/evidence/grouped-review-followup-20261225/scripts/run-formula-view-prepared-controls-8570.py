"""Capture the requested fixed-value regions without rebuilding or saving them."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

import psutil

BASE = Path("J:/deltasieve-work/post-icde2027/paper-aligned")
WORK = Path("G:/deltasieve-work/post-icde2027")
ROOT = WORK / "sheetshrink-formula-view-prepared-native-8570"
FIXTURES = WORK / "sheetshrink-formula-frozen-copies-8555"
sys.path.insert(0, str(BASE))
from bounded_health_read_v1 import read_health
from native_resource_profile_recovery_v2 import publish_closed_profile_exits
from producer_revision_evidence import digest


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, BASE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    limit = 1 if "--first-only" in sys.argv else 27
    stage_path = WORK / "sheetshrink-qualified-saved-state-view-runtime-8569/proof.json"
    stage = read_health(stage_path)
    runtime = Path(stage["runtime"])
    assert all(digest(runtime / name) == expected for name, expected in stage["files"].items())
    fixtures = read_health(FIXTURES / "results.json")
    assert len(fixtures) == 27
    ROOT.mkdir(exist_ok=True)
    previous_owner = ROOT / "owner.json"
    if previous_owner.exists():
        previous = read_health(previous_owner)
        try:
            assert abs(psutil.Process(previous["pid"]).create_time() - previous["birth"]) >= .01, "Controller still alive"
        except psutil.NoSuchProcess:
            pass
    owner = psutil.Process()
    previous_owner.write_text(json.dumps({"pid": owner.pid, "birth": owner.create_time(),
        "script": str(Path(__file__)), "at": time.time()}), encoding="utf-8")
    native = load("fixed_value_native", "bounded-file-experiment-1315-20261203.py").native
    native.RESERVES = [(drive, {"C": 8.375, "G": 9.5, "V": 6.125}.get(drive, 4.125))
                       for drive in ("C", "G", "V", "I", "J", "D", "E", "F", "R")]
    guard = load("fixed_value_guard", "fair_native_control_guard_20261222_7217.py")
    registration = load("fixed_value_registration", "external_registration_recovery_v1.py")

    def healthy():
        native.require_resources()
        health = read_health(Path("I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json"))
        assert time.time() - health["timestamp"] < 20
        assert not health["action"] and not health["wsl_pids"]
        assert health["sustained_pressure_seconds"] < 30 and health["available_ram_gib"] >= 8
        assert abs(psutil.Process(health["watcher_pid"]).create_time() - health["watcher_birth"]) < .01

    def restore(directory, stop):
        return registration.restore_closed_case_registrations(
            directory, stop, native=native,
            module=runtime / "office-capture/TargetedExternalRegistrationRecovery.psm1",
            launcher=runtime / "office-capture/run-targeted-comparison.ps1")

    os.environ.update(EXCEL_SHRINK_SYSTEM_RESERVE_MIB="8192", EXCEL_SHRINK_TARGETED_MINIMIZE_EXCEL="1",
        EXCEL_SHRINK_CAPTURE_DIR=str(runtime / "office-capture"), EXCEL_SHRINK_WEBVIEW_PROFILE_CAPACITY="6",
        EXCEL_SHRINK_WEBVIEW_PROFILE_POOL=str(WORK / "production-v43-20261201/profiles"))
    for key in ("EXCEL_SHRINK_EXPECTED_DESKTOP", "EXCEL_SHRINK_MANUAL_PRIVACY_HANDOFF",
                "EXCEL_SHRINK_WORKBOOK_POOL_CONNECTION", "EXCEL_SHRINK_RESIDENT_PROFILE_ROOT",
                "EXCEL_SHRINK_DIAGNOSTIC_SHAPE_SHEET", "EXCEL_SHRINK_DIAGNOSTIC_SHAPE_RANGE"):
        os.environ.pop(key, None)
    results = []
    for fixture in [fixtures[0], *fixtures[25:]]:
        index = fixture["index"]
        case = ROOT / f"case-{index:02}"
        proof_path = case / "proof.json"
        if proof_path.exists():
            proof = read_health(proof_path)
            assert proof["status"] == "saved_state_native_control_completed_pending_pixel_assessment"
            assert digest(proof["reference"]) == proof["reference_sha256"]
            receipt = read_health(case / "native-control.receipt.json")
            assert receipt["returncode"] == 0 and receipt["job_counters"]["active_processes"] == 0
            results.append(proof)
            continue
        assert not case.exists(), "Preserve failed attempts; choose a fresh attempt path after inspecting them"
        (case / "temp").mkdir(parents=True)
        (case / "observatory").mkdir()
        for binding in fixture["outputs"].values():
            assert digest(binding["path"]) == binding["sha256"]
        command = ["C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-STA",
            "-ExecutionPolicy", "Bypass", "-File", str(runtime / "office-capture/run-targeted-comparison.ps1"),
            "-Binary", str(runtime / "deltasieve.exe"), "-Original", fixture["outputs"]["left"]["path"],
            "-Default", fixture["outputs"]["right"]["path"], "-Output", str(case / "comparison"),
            "-ObservatoryGroup", str(case / "observatory"), "-ManualPrivacyHandoff",
            "-ReferencePlan", fixture["plan"], "-SavedState",
            "-OperationTimeoutSeconds", "180", "-CaptureIdleTimeoutSeconds", "300"]
        print(f"Saved-state control {index + 1}/27: {fixture['book']}", flush=True)
        receipt = guard.run_control(command, case, native=native,
            profile_pool=WORK / "production-v43-20261201/profiles", publish_profile_exits=publish_closed_profile_exits,
            require_healthy_desktop=healthy, restore_closed_registrations=restore, timeout_seconds=600)
        assert receipt["returncode"] == 0 and receipt["job_counters"]["active_processes"] == 0
        reference_path = case / "comparison/reference.json"
        reference = read_health(reference_path)
        assert reference["status"] == "completed" and not reference["error"]
        assert reference["selection"] == "explicit_saved_state_reference_plan"
        assert reference["full_rebuild_performed"] is False and reference["save_performed"] is False
        assert "original_rebuilt_sha256" not in reference and "default_rebuilt_sha256" not in reference
        assert len(reference["regions"]) == len(fixture["source"]["findings"])
        for binding in fixture["outputs"].values():
            assert digest(binding["path"]) == binding["sha256"]
        proof = {"index": index, "book": fixture["book"],
            "status": "saved_state_native_control_completed_pending_pixel_assessment",
            "reference": str(reference_path), "reference_sha256": digest(reference_path),
            "regions": len(reference["regions"]), "rebuild_performed": False, "save_performed": False,
            "stage_sha256": digest(stage_path), "fixture_results_sha256": digest(FIXTURES / "results.json"),
            "researcher_reviews_added": 0}
        proof_path.write_text(json.dumps(proof, indent=2), encoding="utf-8")
        results.append(proof)
        (ROOT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps(proof), flush=True)
    (ROOT / "progress.json").write_text(json.dumps({"completed_native_controls": len(results), "total_controls": 27,
        "status": "native_saved_state_controls_in_progress" if len(results) < 27 else "all_native_controls_completed_pending_assessment",
        "results": results}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
