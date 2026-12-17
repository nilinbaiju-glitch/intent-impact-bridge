"""End-to-end tests: real server, real rules.json and carbon_factors.json, snapshot files shaped like the add-in's.

Run from the project folder: python tests/test_e2e.py   (exits 1 if any test fails)
Works on a temporary copy of the project, so data/ and any running server on port 8000 are never touched.
"""
import glob
import json
import os
import sys

import e2e_fixture as fx
from e2e_harness import SRC, check, fails, finish, get, rule, run, write

factors = {f["id"]: f for f in json.load(open(os.path.join(SRC, "data", "carbon_factors.json")))["factors"]}
per_m3 = lambda fid: factors[fid]["kgCO2e_per_m3"]  # noqa: E731
expected_total = 3.0 * per_m3("concrete") + 1.5 * per_m3("plasterboard") + 0.1 * per_m3("timber")
B = fx.model()
ALL = [e["id"] for e in B["elements"]]

s, md = run(fx.model())
i = s["impact"]
check("No edits: nothing changed, no new failures, carbon change 0.0",
      not i["changed"] and i["rule_results"]["new_failure_count"] == 0 and i["carbon_delta_kg"] == 0.0, i["carbon_delta_kg"])
check(f"Carbon total matches the factor table by hand ({expected_total} kg)",
      abs(i["baseline_carbon_kg"] - expected_total) < 1e-6, i["baseline_carbon_kg"])
a = i["carbon_audit"]
check("Floor with no material layers is reported as unmeasured, not as zero",
      a["unmeasured_element_count"] == 1 and a["measured_element_count"] == 3, a)

s, md = run(fx.shift(B, ALL, dx=0.05))
i = s["impact"]
check("Pure 50 mm move of the whole model: carbon change is exactly 0.0", i["carbon_delta_kg"] == 0.0, i["carbon_delta_kg"])
f = fails(s, "primary_grid_lock")
check("Pure 50 mm move breaks primary_grid_lock (0.025 m) as a new failure",
      fx.W1 in f and f[fx.W1]["status_change"] == "new", f)
check("Same move leaves door_clear_width passing", rule(s, "door_clear_width")["status"] == "passed")

s, md = run(fx.shift(B, [fx.W2], dy=0.2))
check("Partition moved 200 mm: partition_shift (300 mm) passes, carbon 0.0",
      rule(s, "partition_shift")["status"] == "passed" and s["impact"]["carbon_delta_kg"] == 0.0)

s, md = run(fx.room_area(fx.shift(B, [fx.W2], dy=-0.5), 16.0))
room = next((r for r in s["impact"]["room_area_deltas"] if r["id"] == fx.R1), {})
check("Partition moved 500 mm fails partition_shift", fx.W2 in fails(s, "partition_shift"))
check("The same wall move shows in room_area_deltas (-2.5 m2, wall listed)",
      room.get("delta_m2") == -2.5 and fx.W2 in room.get("changed_boundary_ids", []), room)
check("Room losing 13.5% of its area fails room_min_area (10% limit)", fx.R1 in fails(s, "room_min_area"))

s, md = run(fx.edit(B, fx.D1, door_width_m=0.75, name="0750 x 2100mm", type_name="0750 x 2100mm"))
f = fails(s, "door_clear_width")
check("Door narrowed to 750 mm fails door_clear_width as a new failure",
      fx.D1 in f and f[fx.D1]["status_change"] == "new", f)
check("Markdown report lists the door failure as new", "0750 x 2100mm (Doors, door-0003)" in md and "Status: new" in md)

cur = fx.model()
cur["elements"] = [e for e in cur["elements"] if e["id"] not in (fx.W1, fx.D1)]
s, md = run(cur)
check("Deleting the primary wall fails keep_primary_and_openings for the wall and its door",
      {fx.W1, fx.D1} <= set(fails(s, "keep_primary_and_openings")))

s, md = run(fx.edit(B, fx.W1, materials=[{"material_name": "Timber CLT", "volume_m3": 3.0, "area_m2": 15.0}]))
want = round(3.0 * (per_m3("timber") - per_m3("concrete")), 3)
check(f"Material swap concrete to timber changes carbon by {want} kg",
      abs(s["impact"]["carbon_delta_kg"] - want) < 1e-6, s["impact"]["carbon_delta_kg"])

s, md = run(fx.model(truncated=True), baseline=fx.model(truncated=True))
w = " ".join(s["impact"]["warnings"])
check("Capped export: state warns it is not a full check", "1500 element cap" in w and "not a full check" in w, w)
check("Capped export: coverage passes truncated to the viewer", s["coverage"]["truncated"] is True)
check("Capped export: report says it is not a full check", "not a full check of the scope" in md)

links = ("Structure.rvt", "MEP.rvt")
s, md = run(fx.model(links=links), baseline=fx.model(links=links))
w = " ".join(s["impact"]["warnings"])
check("Linked models: state warning names both links", "2 linked models are not analysed" in w and "MEP.rvt" in w, w)
check("Linked models: report lists them", "Linked models not analysed: Structure.rvt, MEP.rvt" in md)

big = fx.model()
big["elements"] = [dict(big["elements"][0], id=f"x{n}") for n in range(2001)]
write("latest_state.json", big)
status, body = get("/api/state")
check("Over 2,000 elements is refused with a clear 400", status == 400 and "invalid_snapshot" in body, body[:200])

status, html = get("/")
check("Viewer page has the rules panel, alignment card and export button",
      status == 200 and all(t in html for t in ("Design Rules Pass/Fail", "Geometry Alignment (%)", "Export Review Summary (.md)")))
check("Viewer modules are served", all(get(f"/{m}.js")[0] == 200 for m in ("rules", "coverage", "inspect", "report")))

cs = [p for p in glob.glob(os.path.join(SRC, "revit_addin", "**", "*.cs"), recursive=True)
      if os.sep + "bin" + os.sep not in p and os.sep + "obj" + os.sep not in p]
text = "".join(open(p, encoding="utf-8-sig").read() for p in cs)
check("Revit add-in opens no write Transaction", "new Transaction(" not in text and "TransactionMode.Manual" not in text)
check("Revit add-in export cap is 1,500 elements", "MaxElements = 1500;" in text)

sys.exit(finish())
