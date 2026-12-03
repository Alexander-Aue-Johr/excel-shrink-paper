"""Verify selected old/new surfaces without clearing their raw differences."""
import hashlib
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).parent


def pixels(path):
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        return rgba.size, hashlib.sha256(rgba.tobytes()).hexdigest()


def finding(report, sheet, cell):
    matches = [item for pair in report["comparisons"]
               if (pair.get("left"), pair.get("right")) == ("OR", "SDR")
               for item in pair["findings"]
               if (item["sheet"], item["cell"]) == (sheet, cell)]
    assert len(matches) == 1
    return matches[0]


def main():
    records = json.loads((ROOT / "manifest.json").read_bytes())["artifacts"]
    for record in records:
        data = (ROOT / record["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == record["sha256"]
    surfaces = json.loads((ROOT / "selected-surfaces.json").read_bytes())
    for surface in surfaces:
        for side in surface["sides"]:
            assert pixels(ROOT / side["old"]) == pixels(ROOT / side["new"])
            reports = [json.loads((ROOT / side[key + "_report"]).read_bytes())
                       for key in ["old", "new"]]
            old, current = [finding(report, surface["sheet"], surface["range"])
                            for report in reports]
            for key in ["left_geometry", "right_geometry"]:
                assert old[key] == current[key]
            assert old["capture_extent_ignored"] is True
            assert current["capture_extent_ignored"] is False
            assert current["pixels_differ"] is True
            assert current["geometry_differs"] is True
            assert current["pixels_compared"] is True
    print(f"Verified {len(records)} artifacts and {len(surfaces)} strict recaptured surfaces; raw findings retained.")


if __name__ == "__main__":
    main()
