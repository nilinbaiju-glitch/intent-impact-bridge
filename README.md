# Intent Impact Bridge

A read-only, local research prototype for design review in Revit. It compares the current model with a saved baseline, checks a short list of explicit design rules, and estimates the embodied carbon change from material quantities. Results show in a browser viewer and can be exported as a Markdown review summary.

It is not a compliance tool. The rule thresholds and carbon factors shipped in `data/` are samples for testing. Replace them with your project's figures before relying on any result.

## What it does

1. The Revit add-in exports the elements inside a Scope Box to `data/latest_state.json` every time the model changes, while tracking is on. It never edits the model: every command is `TransactionMode.ReadOnly` and no `Transaction` is opened.
2. `server.py` (Python standard library only) compares that export with one of three saved baselines on every request.
3. The viewer at http://127.0.0.1:8000 shows the result in 3D and polls every 2 seconds.

```
Revit add-in  --JSON files in data/-->  server.py (scorer, rules, carbon)  --HTTP-->  viewer/ (Three.js)
```

## What it checks

### Design rules (the decision signal)

Rules live in `data/rules.json`. Each has an `id`, a `type`, a `reason` shown to reviewers, and an optional `applies_to` filter (`category`, `role`, `family_name`, `name_contains`, `ids`; all given filters must match). Each rule comes back as passed, failed or not applicable. Each failure is marked `new`, `existing` (it already failed at the baseline) or `no_baseline_value`.

| Type | Fails when | Shipped sample |
|---|---|---|
| `min_door_width_m` | A door's clear width is below `value`. If the family has no clear width parameter, the overall width is used and the failure says so. | Doors under 0.80 m |
| `min_room_area_m2` | A room's area is below `value`, or it fell by more than `max_drop_pct` since the baseline. Unplaced or unenclosed rooms are skipped and counted. | 6.5 m2, 10% drop |
| `max_shift_m` | An element moved further than `value` from its baseline position. | Primary elements 25 mm, partitions 300 mm |
| `preserve_element` | A matching element was deleted. With `include_hosted_openings`, its doors and windows are listed too, including those Revit deleted along with the host. | Primary elements and their openings |

Clear width is read from a door parameter named `Clear Width`, `Clear Opening Width`, `Clear_Width`, `ClearWidth` or `IIB_Clear_Width`.

### Embodied carbon (an estimate)

- The add-in reads each element's material volumes and areas from Revit's material layers. Where an element has no layers, it falls back to solid volumes grouped by face material. Each element records which was used in `quantity_source`.
- Each material is matched to the first factor in `data/carbon_factors.json` whose keyword appears in the material name. Volume is used where the factor has a per m3 figure, otherwise area.
- A `Carbon_kg` parameter set on an element in Revit overrides the calculation.
- Elements with no quantities, or no matching factor, are unmeasured. They are reported and never counted as zero. Unmatched material names are listed with counts.
- Carbon depends only on materials and quantities, so a pure move gives a change of exactly 0.0 kg. In Revit, a move can still re-cut wall joins and change a neighbour's volume slightly; that shows as a small real change.
- The shipped factors are labelled `sample_ice_v3_estimate`, A1 to A3 only, rounded from ICE v3 style averages. Biogenic carbon in timber is not counted.

### Supporting measures

- **Changed elements:** moved more than 10 mm, resized, type changed, materials changed, or carbon changed by more than 0.1 kg.
- **Blast radius:** elements within two links of a change, following joins, hosts, openings and room boundaries in both snapshots. A warning is raised above 4. It is a count, not a severity.
- **Room area changes:** rooms whose area changed or whose bounding elements changed, with the change in m2 and per cent.
- **Geometry Alignment (%):** a weighted measure of how far geometry has moved from the baseline. It is not a design check. The weights for each role (primary, secondary, opening, space) are shown in the viewer and returned in every report.

## Coverage and limits

Every export carries a `coverage` record, and the viewer shows it in a banner, for example: `Scope Box: Main Building | 1,111/1,500 elements | 0 linked models excluded | Carbon: A1-A3 sample estimates`.

- **Scope Box cap of 1,500 elements.** Above it the export stops, the banner shows a red CAPPED EXPORT badge, and the state and report both say it is not a full check.
- **Linked models are excluded.** Their names are listed in the banner, the warnings and the report.
- **Categories:** walls, roofs, floors, curtain panels, doors and rooms only. Columns, beams, stairs, MEP and furniture are not exported.
- **Geometry:** positions are compared by bounding box. A rotation or shape edit that keeps the same box is not detected as a move.
- **Ids are Revit UniqueIds.** Deleting and redrawing an element shows as removed plus added.
- **Single user, local only.** The server binds to 127.0.0.1 with no authentication and reads files from `data/`. Run one Revit session against one project folder at a time.
- **Three baselines at most.** Saving a fourth replaces one of the three slots.
- **Factor matching is by keyword.** Generic material names such as "Default Wall" match nothing and stay unmeasured until you rename the material or add a keyword.

## Safety limits

| Where | Limit | On breach |
|---|---|---|
| Revit export | 1,500 elements per Scope Box | Stops collecting, marks the export as capped |
| Revit export | 30 materials per element, 1,000 room boundary segments | Extra entries dropped |
| Server | 20 MB per snapshot file | 400 `file_too_large`, before parsing |
| Server | 2,000 elements per snapshot, required keys and numbers checked | 400 `invalid_snapshot` naming the file and element |
| Server | Half-written JSON | Retried once, then 400 `invalid_json` |
| Server | Bad rule or factor entry | That entry is skipped and listed as a warning; scoring continues |
| Viewer | 2,000 elements, 200,000 mesh vertices | Error shown, or falls back to bounding boxes |
| Viewer | 5 s request timeout, one request at a time | Status message, last good scene kept |

Errors from the API come back as JSON with `error`, `error_code`, `file` and `hint`.

## Setup

Requirements: Windows, Revit 2024, 2025 or 2026, Python 3.9 or later (no packages), and a browser with WebGL and internet access (Three.js 0.160 loads from jsDelivr).

1. Build and install the add-in: see `revit_addin/README.md`.
2. In Revit, open the **Intent Impact** tab, pick a Scope Box, then **Save baseline** into slot 1, 2 or 3.
3. Click **Launch and track**. This starts `server.py` and opens the viewer. Closing the viewer stops tracking.

To run the server by hand from the project folder:

```powershell
python server.py
```

## Using the viewer

- **Design Rules Pass/Fail** sits at the top of the sidebar, failed rules first. Click a failure to select and frame that element; the inspector explains which rule broke and why it exists.
- **Failed rules only** and **Changes and blast radius only** filter the 3D view. Category chips hide whole categories.
- **Export Review Summary (.md)** downloads the same review as `GET /api/report`.
- Click an element to inspect it: materials, quantity source, matched carbon factor, failed rules, rooms affected and connected elements. Faded walls, roofs and floors are clicked through. Shift+Click or **Next behind** steps to the next element along the same line.
- Keys: Esc clears the selection, R resets the view. The button at the bottom left switches between light and dark mode.

## API

| Request | Returns |
|---|---|
| `GET /api/state[?baseline=N]` | Elements, baseline elements, `impact` (rule results, changes, room area changes, carbon audit, warnings) and `coverage` |
| `GET /api/report[?format=md\|json&baseline=N]` | The review summary |
| `GET /api/config` | Problems found in `rules.json` and `carbon_factors.json` |
| `GET /api/baselines` | Saved baseline slots |
| `GET /api/session`, `POST /api/session/heartbeat`, `POST /api/session/stop` | Viewer and tracking state |

## Tests

```powershell
python scorer.py
```

Runs the scorer self-tests on a small in-memory model with fixed rules and factors.

```powershell
python tests/test_e2e.py
```

Runs the end-to-end tests: it starts a real server on a free port against a temporary copy of the project, using the shipped `rules.json` and `carbon_factors.json`. It covers rule failures (door width, room area, grid lock, partition shift, deleted primary wall and its door), a carbon change of exactly 0.0 on pure moves, a material swap, unmeasured elements, the capped-export warning, excluded-link reporting, the 2,000 element refusal, the viewer files, and a check that the add-in source opens no write transaction. It never touches `data/` or a server already running on port 8000.

## Project files

| Path | Role |
|---|---|
| `revit_addin/` | C# add-in: export, baselines, tracking, ribbon |
| `server.py`, `state.py`, `report.py`, `baselines.py`, `session.py` | HTTP server, loading and validation, review summary |
| `scorer.py`, `alignment.py`, `rules.py`, `rule_checks.py`, `carbon.py`, `validate.py` | Comparison, rules and carbon |
| `data/rules.json`, `data/carbon_factors.json` | Editable rules and factors |
| `viewer/` | Browser viewer |
| `tests/` | End-to-end tests with their own fixtures |
| `Intent-Impact Bridge.dyn` | Dynamo graph for the older exporter. Set its project folder node to your own folder first. |
| `revit_dynamo/export_revit_state.py` | Older Dynamo exporter. It writes no material quantities or coverage record, so carbon is measured only where a `Carbon_kg` parameter is set, and a coverage warning is shown. Use the add-in. |

## Not in this repository

- **Revit models.** Bring your own. The add-in works on any model with a Scope Box.
- **Exported snapshots and baselines.** The add-in writes `data/latest_state.json`, `data/baseline_*.json` and `data/addin_settings.json` on first use. Git ignores them.
- **Built binaries.** Build the add-in from source as described in `revit_addin/README.md`.
