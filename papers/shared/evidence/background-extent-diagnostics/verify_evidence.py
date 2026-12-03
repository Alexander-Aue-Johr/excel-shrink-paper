"""Verify native verdict preservation and diagnostic payload bindings."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).parent


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def projection(report):
    fields = ["sheet", "cell", "pixels_differ", "geometry_differs",
              "blank_margin_ignored", "capture_extent_ignored", "empty_geometry_ignored",
              "pixels_compared", "rendering_differs", "left_rendering", "right_rendering",
              "left_geometry", "right_geometry"]
    return [[{key: finding.get(key) for key in fields} for finding in pair["findings"]]
            for pair in report["comparisons"]]


def main():
    for item in read("manifest.json")["artifacts"]:
        assert digest(ROOT / item["path"]) == item["sha256"]
    qualification = read("proofs/background-schema-native-qualification-proof-635-20261203.json")
    for result in qualification["results"]:
        folder = ROOT / "native" / result["label"]
        bundle = json.loads((folder / "bundle.json").read_bytes())
        for name, identity in {"report.json": bundle["report"], **bundle["images"],
                               **bundle.get("artifacts", {})}.items():
            assert digest(folder / name) == identity["sha256"]
        for phase in ["native", "retention"]:
            assert result[phase]["returncode"] == 0
            assert result[phase]["job_counters"]["active_processes"] == 0
    before = read("baseline/retained/report.json")
    after = read("native/fevs-real-input/report.json")
    assert projection(before) == projection(after)
    assert before["capture_counts"] == after["capture_counts"]
    assert before["portable_report"]["different_regions"] == after["portable_report"]["different_regions"] == 255
    diagnoses = after["background_extent_diagnostics"]["regions"]
    assert len(diagnoses) == 255
    for region in diagnoses:
        diagnosis = region["diagnosis"]
        assert diagnosis["exclusive_cause_proven"] is False
        assert diagnosis["review_status"] == "visual_review_required"
        assert diagnosis["image_dimensions"]["image_width"] > 0
        assert "images" not in diagnosis
    for name in ["value-change", "geometry-change"]:
        report = read(f"native/{name}/report.json")
        assert report["portable_report"]["different_regions"] > 0
        assert report["background_extent_diagnostics"]["regions"] == []
    print("Verified complete native bundles, all255raw verdicts and two visible negatives; no findings cleared.")


if __name__ == "__main__":
    main()
