"""Check Power BI bindings, the Kira CSV contract, and local setup."""

import csv
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from src.assistant.call_history import _METRIC_FIELDS


ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "reports" / "power-bi"
MODEL = Path("KiraCalls.SemanticModel/model.bim")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PowerBiReportTests(unittest.TestCase):
    def test_project_references_and_visual_bindings(self):
        shortcut = read_json(PROJECT / "KiraCalls.pbip")
        report = PROJECT / shortcut["artifacts"][0]["report"]["path"]
        reference = read_json(report / "definition.pbir")["datasetReference"]["byPath"]["path"]
        table = read_json(report / reference / "model.bim")["model"]["tables"][0]
        fields = {
            "Column": {column["name"] for column in table["columns"]},
            "Measure": {measure["name"] for measure in table["measures"]},
        }
        pages = report / "definition/pages"
        metadata = read_json(pages / "pages.json")
        self.assertIn(metadata["activePageName"], metadata["pageOrder"])
        for name in metadata["pageOrder"]:
            page = read_json(pages / name / "page.json")
            self.assertEqual(page["name"], name)
            visuals = list((pages / name / "visuals").glob("*/visual.json"))
            self.assertTrue(visuals)
            slicers = set()
            for path in visuals:
                container = read_json(path)
                self.assertEqual(container["name"], path.parent.name)
                position = container["position"]
                for axis, size in (("x", "width"), ("y", "height")):
                    self.assertGreaterEqual(position[axis], 0)
                    self.assertLessEqual(position[axis] + position[size], page[size])
                visual = container["visual"]
                for role in visual["query"]["queryState"].values():
                    for projection in role["projections"]:
                        kind, binding = next(iter(projection["field"].items()))
                        self.assertEqual(binding["Expression"]["SourceRef"]["Entity"], table["name"])
                        self.assertIn(binding["Property"], fields[kind])
                        if visual["visualType"] == "slicer":
                            slicers.add(binding["Property"])
            self.assertEqual(slicers, {"direction", "consent", "simulation_date_utc"})

    def test_example_matches_documented_export_and_keeps_blank_times(self):
        table = read_json(PROJECT / MODEL)["model"]["tables"][0]
        self.assertEqual(tuple(column["sourceColumn"] for column in table["columns"]),
                         (*_METRIC_FIELDS, "data_source"))
        lines = table["partitions"][0]["source"]["expression"]
        example = [json.loads(line.strip().rstrip(",")) for line in lines if line.strip().startswith('"')]
        documented = (ROOT / "docs/CALL_PERFORMANCE_ANALYSIS.md").read_text(encoding="utf-8")
        self.assertIn("\n".join(example), documented)
        rows = list(csv.DictReader(example))
        self.assertEqual(tuple(rows[0]), _METRIC_FIELDS)
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row["render_ms"] == "" for row in rows))
        self.assertEqual(sum(row["outcome"] == "completed" for row in rows), 3)
        self.assertEqual(sum(int(row["new_tasks"]) + int(row["reused_tasks"]) > 0 for row in rows), 2)

    @unittest.skipUnless(shutil.which("pwsh"), "PowerShell is unavailable")
    def test_local_setup_binds_one_csv_and_preserves_existing_files(self):
        target = Path(self.enterContext(tempfile.TemporaryDirectory())) / "Local report"
        target.mkdir()
        snapshot = target / "kira-simulated-calls.csv"
        snapshot.write_text("fixture", encoding="utf-8")
        command = ["pwsh", "-NoProfile", "-File", str(ROOT / "scripts/prepare-power-bi.ps1"),
                   "-Destination", str(target)]
        subprocess.run(command, check=True, capture_output=True)
        self.assertTrue((target / "KiraCalls.pbip").is_file())
        model = read_json(target / MODEL)["model"]
        self.assertIn(str(snapshot), model["expressions"][0]["expression"])
        saved = (target / MODEL).read_bytes()
        subprocess.run(command, check=True, capture_output=True)
        self.assertEqual(snapshot.read_text(encoding="utf-8"), "fixture")
        self.assertEqual((target / MODEL).read_bytes(), saved)
