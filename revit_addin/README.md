# Intent Impact Bridge: Revit add-in

A Revit ribbon add-in for Revit 2024, 2025 and 2026. It exports the model to `data/latest_state.json`, keeps up to 3 baseline versions, starts the local `server.py`, and opens the Three.js viewer that compares the two.

Reading the model is read-only: no Revit `Transaction` is opened, and every command is marked `TransactionMode.ReadOnly`.

## Ribbon buttons

The buttons sit on the **Intent Impact** tab, in the **Tracking** panel.

| Button | Icon | What it does |
|---|---|---|
| Launch and track | Green play | Exports the model, makes sure this project's `server.py` is on port 8000, opens `http://127.0.0.1:8000` and turns tracking on. |
| Save baseline | Blue download arrow | Saves the model into slot 1, 2 or 3 with a label. Asks before replacing a used slot. Other slots are never touched. |
| Stop tracking | Orange pause | Pauses tracking. Only enabled while tracking is on. Changes no files. |
| Scope box | Purple dashed box | Limits exports and baselines to one scope box, or the whole model. Remembered for each project. |

## Tracking

- While tracking is on, any model change triggers a fresh export about 1.5 seconds after the last edit. Routine exports never show a popup.
- Tracking stops by itself when:
  - the viewer tab is closed (after a 6 second grace period, so a page reload does not count)
  - the viewer sends no heartbeat for 120 seconds
  - `server.py` stops responding
  - the model is closed
- When tracking stops, the Stop tracking button greys out and the Launch tooltip gives the reason. The viewer's badge changes from **Tracking: Active** to **Tracking: Paused**.
- A popup appears only when something fails: an export fails 3 times in a row, or a save or launch cannot finish.
- Saved baselines are never changed by stopping, pausing or closing anything.

## Files written

All files go in the `data` folder next to `server.py`.

| File | Written by |
|---|---|
| `latest_state.json` | Launch and track, each tracked change, and Save baseline |
| `baseline_1.json` to `baseline_3.json` | Save baseline (one slot each time) |
| `baselines_index.json` | Save baseline: labels, timestamps, scope box, element count and the active slot |
| `addin_settings.json` | Scope box: the last scope box for each project (up to 50 projects) |

Every write goes to a uniquely named temporary file first and then replaces the target, so the server never reads half a file. Another exporter writing at the same time cannot collide with it.

## Limits

- **Elements:** each export stops at 1,500 elements and sets `truncated` in the metadata. The scorer and viewer refuse more than 2,000. Launch mentions the cap once per project per session; use Scope box to narrow the export.
- **Meshes:** walls and roofs are sent as real triangulated solids, so sloped roofs and wall openings keep their shape. Each element may have up to 4,000 vertices, and each export up to 150,000. Anything larger falls back to its bounding box.
- **Doors:** sent as compact boxes built from their location, facing direction, width and height. The family bounding box, which includes swing arcs, is not used.
- **Scope boxes:** a rotated scope box uses its axis-aligned extents.

## Port 8000

When you click Launch and track, the add-in checks what is on port 8000:

- **Nothing:** it starts `server.py` with `python`, then `py -3`, or the path in `IIB_PYTHON`.
- **This project's current server:** it is reused. The add-in recognises it through `GET /api/info`.
- **An older or other copy of `server.py`:** the add-in names the process and its PID, and asks whether to close it and start a fresh one. Nothing is closed without your answer.
- **Another program:** the add-in names it and stops. It never closes programs that are not Python.

When Revit closes, the add-in stops only a server that it started itself.

## Building

You need the .NET 8 SDK. Revit 2024 builds for .NET Framework 4.8; 2025 and 2026 build for .NET 8. Run these from this folder:

```powershell
dotnet build -c Release -p:RevitVersion=2026
```

Use `-p:RevitVersion=2024` or `2025` for the other versions. The DLL goes to `bin\Release\<version>\IntentImpactBridge.dll`.

The Revit API is taken from `C:\Program Files\Autodesk\Revit <version>` if that version is installed. Otherwise the Nice3point reference packages are used. Close Revit before rebuilding, because Revit locks the DLL while it is loaded.

### Icons

The PNG icons in `Resources` are embedded in the DLL. To change them, edit and run `Resources\make-icons.ps1`, then rebuild. The script draws each icon on a 32-unit grid at 16 px and 32 px, using coloured tiles with white symbols and a dark rim, so they read on both light and dark Revit themes.

## Installing

```powershell
.\install-addin.ps1 -RevitVersion 2026
```

This writes `IntentImpactBridge.addin` to `%APPDATA%\Autodesk\Revit\Addins\<version>` and points it at the built DLL. Then restart Revit. The first time Revit loads the add-in, it asks about an unsigned add-in: choose **Load Once** or **Always Load**.

The add-in finds `server.py` by searching the folders above the DLL. If you move the DLL elsewhere, set the `IIB_ROOT` environment variable to the project folder.

## Troubleshooting

| What you see | What to do |
|---|---|
| "Could not find server.py" | Set `IIB_ROOT` to the folder that holds `server.py` and `scorer.py`, then restart Revit. |
| "Could not start server.py" | Install Python 3.9 or later, or set `IIB_PYTHON` to the full path of `python.exe`. |
| "Port 8000 is in use by ..." | Close the program it names, then launch again. |
| Exports keep being replaced | Another exporter, such as the Dynamo script on a periodic run, is writing `latest_state.json`. Set it to Manual while you use the add-in. |
| The viewer badge says Paused | Tracking is off. Use Launch and track. |
