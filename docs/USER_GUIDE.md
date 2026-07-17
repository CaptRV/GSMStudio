# GSM State Machine Studio — User Guide

_Status: Phase 1, Sections 1.1–1.6 core wiring complete. The app is now
genuinely usable for creating and editing a state machine and round-tripping
it through JSON/binary. See "What's real vs. placeholder" below for the
remaining stubs._

## 1. Install

```
py -m pip install -r GSMStudio/requirements.txt
```

Installs PySide6, pytest, and pytest-qt.

## 2. Run the application

```
cd GSMStudio
py main.py
```

You should see a dark-themed window with:
- **Left dock** — navigation list, project info panel (live), binary size
  estimate panel (live)
- **Center** — an editable state table, library tabs (Commands / Responses /
  Response Checks / Variables, showing live data) and a graph placeholder
- **Right dock** — state inspector (details / links / parameters), updating
  as you select rows
- **Toolbar / menu bar** — New, Open, Save, Import/Export, Undo/Redo,
  Validate, Preview

Close the window normally (X button or File → Exit) to exit.

## 3. What's real vs. placeholder now

| Area | Status |
|---|---|
| Window shell, docks, menus, dark theme | ✅ Real |
| **Add / Delete / Duplicate State** (table toolbar buttons and Edit menu) | ✅ Real — mutates the project via `ProjectController`, fully undoable |
| State table — editing Name/Description/Retry/Timeout/Delay/Lengths/Restart Count | ✅ Real — type directly into the cell |
| State table — Restart Module / Preemptive checkboxes | ✅ Real |
| State table — Command / Response / Operation / Response Check columns | ✅ Real — dropdown of existing library entries; typing a new value auto-creates it (dedup enforced) |
| State table — Next Success / Next Failure columns | ✅ Real — dropdown of all states; single-click on a filled cell navigates to that state |
| Prev States column | ✅ Real, computed live — click navigates if there's exactly one |
| Inspector — details/links/parameters | ✅ Real, updates on row selection |
| Inspector hyperlinks (Prev / Next Success / Next Failure) | ✅ Real — click selects + scrolls the table |
| Library tabs (Commands/Responses/Response Checks/Variables) | ✅ Real, live "Used In States" reference counts |
| Library tab Add / Edit / Delete buttons | ✅ Real — Add/Edit prompt via a text dialog; Delete is blocked with a warning if the entry is still referenced by any state |
| Undo / Redo (toolbar, menu, buttons enabled/disabled correctly) | ✅ Real |
| New / Open / Save / Save As | ✅ Real — real file dialogs, JSON round-trip |
| Import JSON / Import Binary / Export JSON / Export Binary | ✅ Real |
| Live project info + binary size panels | ✅ Real, refresh after every edit |
| **Move Up / Move Down** (table toolbar) | ⚠️ Stub — shows a status message; state IDs are permanent and row reordering isn't implemented yet |
| **Show Links** toggle | ⚠️ Stub — button exists, not wired to any highlighting |
| Library tab Import CSV / Export CSV buttons | ⚠️ Stub — not wired to anything yet (no status message either) |
| Validate, Preview HTML, Export HTML Tree, Export Text Report, Generate | ⚠️ Stub — status message only; these are Phase 2 features per the spec |
| Left nav switching the center view for Commands/Responses/etc. | ⚠️ Stub — nav selection is tracked but the center panel always shows the States table (matches the spec's "placeholder panels for non-State views" note) |
| Autosave on a timer | ⚠️ Not started — the `AutosaveService` exists and is tested, but nothing calls it on a schedule yet |

## 4. Try it — a 2-minute walkthrough

1. `py main.py`
2. Click **＋ Add State** twice — two rows appear (`NEW_STATE`, `NEW_STATE`)
3. Double-click the **State Name** cell of row 1, type `ECHO_OFF`, Enter
4. Double-click the **AT Command** cell, type `ATE0`, Enter — this creates a
   Command Library entry; check the **COMMANDS** tab at the bottom to see it
5. Double-click the **Next Success** cell of row 1, pick row 2 from the
   dropdown — row 1 now appears in row 2's **Prev States** column
6. Select row 2 in the table — the right Inspector updates with its details
   and a clickable "Prev" link back to row 1
7. Click that Prev link — the table selects and scrolls to row 1
8. Ctrl+Z / Ctrl+Y — undo/redo the last edit
9. In the **COMMANDS** tab, select the `ATE0` row and click **✖ Delete** — it's
   blocked with a warning because a state still uses it
10. Change row 1's **AT Command** cell to a different value (e.g. `ATE1`), then
    delete `ATE0` from the COMMANDS tab again — it succeeds since nothing
    references it anymore
11. File → Save As… → save as `demo.json`, then File → New, then File → Open…
    and reopen `demo.json` — your two states come back

## 5. Exercise the backend directly from a Python shell

This still works exactly as before, for scripting or quick experiments
outside the GUI:

```
py
```

```python
from gsm_studio.app.controllers import ProjectController
from gsm_studio.app.services.project_service import (
    save_project_json, load_project_json,
    export_project_binary, import_project_binary,
    estimate_binary_size,
)

ctrl = ProjectController()
s0 = ctrl.add_state("ECHO_OFF")
s1 = ctrl.add_state("SIGNAL_QUALITY")
ctrl.set_state_command(s0, "ATE0")
ctrl.set_state_response(s0, "OK")
ctrl.update_state(s0, next_success_id=s1, retry_count=5, timeout_sec=2)
print(ctrl.get_previous_states(s1))          # [0]

save_project_json(ctrl.project, "demo_project.json")
export_project_binary(ctrl.project, "gsmConfig.bin")
print(estimate_binary_size(ctrl.project))
```

## 6. Run the automated test suite

```
cd GSMStudio
py -m pytest gsm_studio/tests/ -v
```

57 tests currently pass — the original 27 backend tests, 9 `state_table_model`
tests, 7 controller library-CRUD tests, and 12 `pytest-qt`-driven tests that
click real buttons (including the library tab Add/Edit/Delete buttons) and
drive the real MainWindow. See `TEST_SCENARIOS.md` for what each one proves.
