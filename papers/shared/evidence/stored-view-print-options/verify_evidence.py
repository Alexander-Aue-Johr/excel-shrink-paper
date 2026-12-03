"""Verify packaged native outcomes without claiming missing baseline pixels."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((ROOT / name).read_bytes())


def main():
    manifest = read("manifest.json")
    for item in manifest["artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    qualification = read("proofs/stored-view-print-options-native-proof-685-20261203.json")
    expected = {"actual-layouty2018": (9, 0), "stored-options-only": (0, 0),
                "active-formulas": (1, 1), "visible-cell": (1, 1)}
    for result in qualification["results"]:
        folder = ROOT / "native" / result["label"]
        bundle = json.loads((folder / "bundle.json").read_bytes())
        identities = {"report.json": bundle["report"], **bundle["images"],
                      **bundle.get("artifacts", {})}
        for name, identity in identities.items():
            assert digest(folder / name) == identity["sha256"]
        assert digest(folder / "report.json") == result["report_sha256"]
        report = json.loads((folder / "report.json").read_bytes())
        captures, differences = expected[result["label"]]
        assert report["capture_counts"].get("OR", 0) == captures
        assert report["portable_report"]["different_regions"] == differences
        for phase in ["native", "retention"]:
            assert result[phase]["returncode"] == 0
            assert result[phase]["job_counters"]["active_processes"] == 0
    baseline = read("baseline/retained/report.json")
    assert baseline["capture_counts"]["OR"] == 1289
    assert baseline["portable_report"]["different_regions"] == 0
    print("Verified manifest, four full candidate packages and baseline metadata; baseline images not packaged.")


if __name__ == "__main__":
    main()
