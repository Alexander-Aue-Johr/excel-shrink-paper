"""Launch one fresh observation only after its exact current-runtime admission."""
import hashlib
import json
from pathlib import Path
import psutil
import subprocess
import sys
import time

BASE = Path(__file__).parent
ROOT = Path("I:/deltasieve-work/post-icde2027/current-registration-48h-20261216-3761")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    qualification_path = BASE / "current-runtime-soak-pilot-qualification-20261216-3758.json"
    qualification = json.loads(qualification_path.read_bytes())
    assert qualification["status"] == "three_current_runtime_oracle_cycles_closed"
    assert qualification["runtime_asset_revision"] == 179
    source = Path(qualification["source"])
    assert digest(source) == qualification["source_sha256"]
    for path, identity in qualification["bindings"].items():
        assert digest(Path(path)) == identity
    previous_path = Path("I:/deltasieve-work/post-icde2027/current-registration-48h-20261216-3759/state.json")
    previous = json.loads(previous_path.read_bytes())
    assert previous["status"] == "stopped_at_requested_boundary"
    try:
        assert abs(psutil.Process(previous["pid"]).create_time() - previous["birth"]) > .01
    except psutil.NoSuchProcess:
        pass
    for process in psutil.process_iter(["name", "cmdline"]):
        args = process.info["cmdline"] or []
        assert not ((process.info["name"] or "").lower().startswith("python") and len(args) > 1 and Path(args[1]) == source), "Another current-runtime observation is live"
    assert not ROOT.exists()
    health_path = Path("I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json")
    health = json.loads(health_path.read_bytes())
    assert time.time() - health["timestamp"] < 20 and not health["wsl_pids"] and not health["action"]
    assert abs(psutil.Process(health["watcher_pid"]).create_time() - health["watcher_birth"]) < .01
    command = [sys.executable, str(source), "--root", str(ROOT), "--prefix", "sv3761", "--hours", "48", "--interval", "300"]
    proof_path = BASE / "current-runtime-48h-start-admission-20261216-3761.json"
    assert not proof_path.exists()
    proof_path.write_text(json.dumps(dict(at=time.time(), qualification=str(qualification_path), qualification_sha256=digest(qualification_path), source_sha256=digest(source), root=str(ROOT), command=command, prior_unadmitted_attempt=str(previous_path), prior_state_sha256=digest(previous_path), scope="Fresh48h from zero only. No interrupted or unadmitted hours inherited. Completion still requires independent sample continuity, resource-growth, profile/session and retained evidence audit."),indent=2),encoding="utf-8")
    print("Admitted fresh current-runtime48h observation; prior attempts preserved.", flush=True)
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
