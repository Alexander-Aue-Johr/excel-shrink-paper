"""Export suspect raw pairs and unchanged-original controls through one owned Excel."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile

import psutil

BASE = Path("J:/deltasieve-work/post-icde2027/paper-aligned")
WORK = Path("G:/deltasieve-work/post-icde2027")
REBUILD = "--rebuild" in sys.argv
ROOT = WORK / ("sheetshrink-chart-rebuild-control-8544" if REBUILD else "sheetshrink-chart-readonly-control-8543")
RUNTIME = WORK / "cp-form-button-build-20261222-7308/runtime"
sys.path.insert(0, str(BASE))
from bounded_health_read_v1 import read_health
from native_resource_profile_recovery_v2 import publish_closed_profile_exits


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, BASE / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare_manual(source, destination):
    """Change only calculation metadata in an owned copy; no cell or chart edits."""
    with zipfile.ZipFile(source) as before, zipfile.ZipFile(destination, "w") as after:
        assert not any(name.startswith("xl/webextensions/") for name in before.namelist())
        for info in before.infolist():
            data = before.read(info.filename)
            if info.filename == "xl/workbook.xml":
                # Preserve namespace prefixes/markup compatibility in the original XML.
                import re
                attributes = b' calcMode="manual" fullCalcOnLoad="0" forceFullCalc="0" calcOnSave="0"'
                match = re.search(rb'<(?:\w+:)?calcPr\b[^>]*/>', data)
                if match:
                    tag = match.group()
                    for name in (b"calcMode", b"fullCalcOnLoad", b"forceFullCalc", b"calcOnSave"):
                        tag = re.sub(rb'\s+' + name + rb'="[^"]*"', b"", tag)
                    tag = tag[:-2] + attributes + b"/>"
                    data = data[:match.start()] + tag + data[match.end():]
                else:
                    raise ValueError("Missing simple calcPr; do not guess a capture preparation")
            after.writestr(copy.copy(info), data)


def create_seed(path):
    parts = {
        "[Content_Types].xml": '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Seed" sheetId="1" r:id="rId1"/></sheets><calcPr calcMode="manual"/></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>',
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data.encode())


def worker():
    plan = read_health(ROOT / "plan.json")
    command = ["C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-STA",
               "-ExecutionPolicy", "Bypass", "-File", str(RUNTIME / "office-capture/workbook-worker.ps1"),
               "-ExcelExecutable", "C:/Program Files/Microsoft Office/root/Office16/EXCEL.EXE",
               "-Seed", str(ROOT / "seed.xlsx"), "-Startup", "owned"]
    environment = dict(os.environ, TEMP=str(ROOT / "temp"), TMP=str(ROOT / "temp"),
                       WEBVIEW2_USER_DATA_FOLDER=str(ROOT / "worker-profile"))
    with (ROOT / "worker-stderr.log").open("xb") as errors:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=errors, text=True, encoding="utf-8", env=environment,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
        lines = queue.Queue(maxsize=8)

        def reader():
            for line in process.stdout:
                if len(line) > 1024 * 1024:
                    raise ValueError("Oversized worker reply")
                lines.put(line)
            lines.put(None)

        threading.Thread(target=reader, daemon=True).start()
        transcript = []

        def receive():
            line = lines.get(timeout=130)
            if line is None:
                raise RuntimeError(f"Worker exited early: {process.poll()}")
            reply = json.loads(line)
            transcript.append(reply)
            (ROOT / "transcript.json").write_text(json.dumps(transcript, indent=2), encoding="utf-8")
            return reply

        def request(kind, **fields):
            frame = {"id": str(uuid.uuid4()), "kind": kind, **fields}
            process.stdin.write(json.dumps(frame, ensure_ascii=True) + "\n")
            process.stdin.flush()
            reply = receive()
            assert reply.get("id") == frame["id"] and reply.get("ok"), reply
            return reply

        process.stdin.write("start\n")
        process.stdin.flush()
        started = receive()
        assert started["event_type"] == "process_started"
        excel = psutil.Process(started["pid"])
        excel_identity = {"pid": excel.pid, "birth": excel.create_time()}
        assert receive()["event_type"] == "ready"
        observations = []
        for index, case in enumerate(plan):
            for lane in ("original", "sheetshrink", "original_repeat"):
                source_lane = "original" if lane == "original_repeat" else lane
                path = Path(case[source_lane]["prepared"])
                assert sha(path) == case[source_lane]["prepared_sha256"]
                request("open", path=str(path))
                saved = None
                if REBUILD:
                    request("rebuild")
                    saved = ROOT / f"case-{index:02}-{lane}-rebuilt.xlsx"
                    request("save_copy", path=str(saved))
                output = ROOT / f"case-{index:02}-{lane}.png"
                reply = request("export_chart", chart_kind="chart_sheet", chart=case["native_sheet"], path=str(output))
                request("close")
                observations.append({"case": index, "book": case["book"], "lane": lane,
                                     "image": str(output), "image_sha256": sha(output), "response": reply,
                                     "saved": str(saved) if saved else None,
                                     "saved_sha256": sha(saved) if saved else None})
                (ROOT / "observations.json").write_text(json.dumps(observations, indent=2), encoding="utf-8")
        request("stop")
        process.stdin.close()
        assert process.wait(timeout=20) == 0
        proof = {"status": "six_raw_pair_and_unchanged_original_exports_completed",
                 "excel": excel_identity, "observations": observations,
                 "rebuild_commands_sent": len(observations) if REBUILD else 0,
                 "save_commands_sent": len(observations) if REBUILD else 0,
                 "scope": "Read-only source pairs in one owned Excel; explicit full rebuild and SaveCopy before capture." if REBUILD
                          else "Read-only raw source pairs with manual calculation. Diagnostic control, not replacement of the prior rebuilt-scene comparisons."}
        (ROOT / "proof.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")


def main():
    if "--worker" in sys.argv:
        worker()
        return
    ROOT.mkdir()
    (ROOT / "temp").mkdir()
    (ROOT / "prepared").mkdir()
    source = read_health(WORK / "sheetshrink-chart-source-audit-8542/proof.json")
    plan = []
    for index, item in enumerate(source["cases"]):
        details = read_health(Path(item["details"]))
        case = {"book": item["book"], "recorded_sheet": item["sheet"]}
        with zipfile.ZipFile(details["files"]["original"]["path"]) as archive:
            names = [sheet.get("name") for sheet in ET.fromstring(archive.read("xl/workbook.xml")).findall("{*}sheets/{*}sheet")]
        name = item["sheet"]
        for _ in range(3):
            if name in names:
                break
            name = name.encode("cp1252").decode("utf-8")
        assert name in names
        case["native_sheet"] = name
        for lane, binding in details["files"].items():
            original = Path(binding["path"])
            assert sha(original) == binding["sha256"]
            destination = ROOT / "prepared" / f"case-{index:02}-{lane}.xlsx"
            prepare_manual(original, destination)
            case[lane] = {**binding, "prepared": str(destination), "prepared_sha256": sha(destination)}
        plan.append(case)
    (ROOT / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    import shutil
    shutil.copyfile(Path(__file__), ROOT / "executed-script.py")
    create_seed(ROOT / "seed.xlsx")
    native = load("chart_control_native", "bounded-file-experiment-1315-20261203.py").native
    native.RESERVES = [(drive, {"C": 8.375, "G": 9.5, "V": 6.125}.get(drive, 4.125))
                       for drive in ("C", "G", "V", "I", "J", "D", "E", "F", "R")]
    guard = load("chart_control_guard", "fair_native_control_guard_20261222_7217.py")

    def healthy():
        native.require_resources()
        health = read_health(Path("I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205/current.json"))
        assert time.time() - health["timestamp"] < 20
        assert not health["action"] and not health["wsl_pids"]
        assert health["sustained_pressure_seconds"] < 30 and health["available_ram_gib"] >= 8
        assert abs(psutil.Process(health["watcher_pid"]).create_time() - health["watcher_birth"]) < .01

    os.environ.update(TEMP=str(ROOT / "temp"), TMP=str(ROOT / "temp"))
    command = [sys.executable, "-u", str(ROOT / "executed-script.py"), "--worker"]
    if REBUILD:
        command.append("--rebuild")
    receipt = guard.run_control(command, ROOT,
        native=native, profile_pool=WORK / "production-v43-20261201/profiles",
        publish_profile_exits=publish_closed_profile_exits, require_healthy_desktop=healthy,
        timeout_seconds=900)
    assert receipt["job_counters"]["active_processes"] == 0
    print(json.dumps({"returncode": receipt["returncode"], "proof": str(ROOT / "proof.json")}))


if __name__ == "__main__":
    main()
