# GSM State Machine Studio (GSMStudio)

A desktop GUI tool (Python + PySide6/Qt) for visually designing, editing, and validating the **GSM modem command state machine** used by the ESP_Tracker firmware. Instead of hand-editing the `gsm_cmd[]` array in `gsm/gsm_commands.c`, you edit states in a spreadsheet-like table and export the result as either a JSON project file or a firmware-ready `gsmConfig.bin` binary.

> **Status:** Phase 1 (core editing, JSON/binary round-trip, undo/redo) is complete and usable. Phase 2 features (Validate, HTML preview/tree, code generation, CSV import/export, row reordering) are stubs. See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for the full real-vs-placeholder matrix.

---

## Table of Contents

- [What it does](#what-it-does)
- [Requirements & Installation](#requirements--installation)
- [Running the application](#running-the-application)
- [UI overview](#ui-overview)
- [Quick walkthrough](#quick-walkthrough)
- [Data model](#data-model)
- [File formats](#file-formats)
  - [JSON project file](#json-project-file)
  - [gsmConfig.bin binary format](#gsmconfigbin-binary-format)
- [Scripting without the GUI](#scripting-without-the-gui)
- [Architecture](#architecture)
- [Running the tests](#running-the-tests)
- [Sample project](#sample-project)
- [Current limitations (Phase 1)](#current-limitations-phase-1)

---

## What it does

The ESP_Tracker firmware drives its GSM modem through a table-driven state machine: each state sends an AT command, waits for an expected response, and transitions to a *next-success* or *next-failure* state, with retry counts, timeouts, and inter-command delays. GSMStudio lets you:

- **Edit states in a live table** — name, AT command, expected response, operation, response check, success/failure transitions, retry count, timeout, delay, response length limits, restart behavior, and preemptive flag.
- **Manage reusable libraries** — Commands, Responses, Operations, Response Checks, and Variables are stored once and referenced by ID from states (relational model, no duplicated strings). Typing a new value in a state cell auto-creates the library entry with deduplication.
- **Navigate the machine** — Next Success / Next Failure dropdowns, a computed *Prev States* column, and clickable hyperlinks in the inspector that jump between linked states.
- **Undo/redo everything** — every mutation goes through a single controller with a full undo stack (Ctrl+Z / Ctrl+Y).
- **Round-trip through two formats** — save/load human-readable JSON projects, and import/export the compact `gsmConfig.bin` binary the firmware consumes, with a live binary-size estimate panel.
- **Guard referential integrity** — deleting a library entry that is still referenced by any state is blocked with a warning showing where it's used.

## Requirements & Installation

- Python 3.10+ (developed on 3.14)
- Windows/macOS/Linux (anywhere PySide6 runs)

From the repository root:

```
py -m pip install -r GSMStudio/requirements.txt
```

This installs the only three dependencies:

| Package | Purpose |
|---|---|
| `PySide6 >= 6.7.0` | Qt 6 GUI framework |
| `pytest >= 8.0.0` | Test runner |
| `pytest-qt >= 4.4.0` | GUI tests that drive the real widgets |

## Running the application

```
cd GSMStudio
py main.py
```

`main.py` configures structured DEBUG logging to the console, then launches the Qt application. Close the window (X or File → Exit) to quit.

## UI overview

The main window is a dark-themed three-pane layout:

| Region | Contents |
|---|---|
| **Left dock** | Navigation list (States / libraries), live **Project Info** panel, live **Binary Size** estimate panel |
| **Center** | The editable **state table**, library tabs (**Commands / Responses / Response Checks / Variables**) with Add/Edit/Delete and live "Used In States" counts, and a graph placeholder |
| **Right dock** | **State inspector** — details, links (clickable Prev / Next Success / Next Failure), and parameters for the selected row |
| **Toolbar / menus** | New, Open, Save, Save As, Import/Export (JSON + Binary), Undo/Redo, Add/Delete/Duplicate State, Validate*, Preview* |

\* stubbed in Phase 1.

Cell editing conventions in the state table:

- **Text/number columns** (Name, Description, Retry, Timeout, Delay, Lengths, Restart Count) — double-click and type.
- **Library columns** (Command, Response, Operation, Response Check) — dropdown of existing entries; typing a new value creates the entry (deduplicated).
- **Transition columns** (Next Success, Next Failure) — dropdown of all states; single-click on a filled cell navigates to that state.
- **Prev States** — read-only, computed live; click navigates when there is exactly one predecessor.
- **Restart Module / Preemptive** — checkboxes.

## Quick walkthrough

1. `py main.py`
2. Click **＋ Add State** twice.
3. Rename row 1 to `ECHO_OFF`; set its **AT Command** to `ATE0` (this auto-creates a Commands library entry — see the COMMANDS tab).
4. Set row 1's **Next Success** to row 2 — row 1 now shows up in row 2's **Prev States**.
5. Select row 2 — the inspector updates; click its **Prev** link to jump back.
6. Try deleting `ATE0` in the COMMANDS tab — blocked while a state references it.
7. **File → Save As…** `demo.json`, **File → New**, **File → Open…** — the project round-trips.

A longer version of this walkthrough is in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Data model

Everything the GUI edits lives in one in-memory container, `GsmProject` ([gsm_studio/app/models/project.py](gsm_studio/app/models/project.py)):

```
GsmProject
├── meta                : ProjectMeta   (name, description, versions, timestamps)
├── commands            : EntryLibrary  (AT command strings)
├── responses           : EntryLibrary  (expected response strings)
├── operations          : EntryLibrary  (firmware operation names → index)
├── response_checks     : EntryLibrary  (firmware response-check names → index)
├── variables           : VariableLibrary
└── state_machine       : StateMachine  (ordered StateEntry rows)
```

`StateEntry` ([gsm_studio/app/models/state_entry.py](gsm_studio/app/models/state_entry.py)) mirrors the firmware's `_gsm_cmd` struct field-for-field. All cross-references (`command_id`, `response_id`, `operation_index`, `response_check_index`, `next_success_id`, `next_failure_id`) are integer foreign keys into the libraries/state machine — never embedded strings. `None` represents the firmware's NA sentinel (`0xFFFF` in the binary).

## File formats

### JSON project file

Human-readable, git-diffable persistence format (File → Save / Open, Import/Export JSON). Top-level shape:

```json
{
  "meta":      { "app_version": "…", "schema_version": 1, "project_name": "…", "…": "…" },
  "libraries": { "commands": [ { "id": 0, "string": "ATE0\r", "description": "" }, … ],
                 "responses": […], "operations": […], "response_checks": […], "variables": […] },
  "state_machine": [ { "id": 0, "name": "ECHO_OFF", "command_id": 0, "…": "…" }, … ]
}
```

See [sample_projects/firmware_gsm_commands.json](sample_projects/firmware_gsm_commands.json) for a complete real-world example.

### gsmConfig.bin binary format

The compact little-endian format the firmware consumes (Import/Export Binary). Defined in [gsm_studio/app/binary/constants.py](gsm_studio/app/binary/constants.py):

```
HEADER (26 bytes)
  4  Magic Number        = 0x47534D43 ("GSMC")
  2  Format Version
  2  Structure Version
  2  Number of Commands
  2  Number of Responses
  2  Number of States
  4  CRC32 (over everything after the header)
  8  Reserved (zero)

COMMAND / RESPONSE TABLES (per entry)
  2  Entry ID
  2  String Length
  N  String bytes (UTF-8, no terminator)

STATE TABLE (25 bytes per state, sorted by state ID)
  2  State ID
  2  Command ID               (0xFFFF = NA)
  2  Response ID              (0xFFFF = NA)
  2  Operation Index          (0xFFFF = NA)
  2  Response Check Index     (0xFFFF = NA)
  2  Next Success State ID    (0xFFFF = NA)
  2  Next Failure State ID    (0xFFFF = NA)
  1  Retry Count
  2  Timeout (seconds)
  2  Delay Between Commands (ms)
  2  Max Response Length
  2  Min Response Length
  1  Restart Count
  1  Flags: bit0 = restart_flag, bit1 = preemptive_flag
```

Operations and Response Checks are **not** written as string tables — the firmware owns those as a fixed enum/function table, so only the integer index is stored inline in each state record. The CRC32 is verified on import.

## Scripting without the GUI

The backend is pure Python with no Qt dependency, so it can be driven from a script or REPL:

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
ctrl.set_state_command(s0, "ATE0")          # auto-creates + dedups the library entry
ctrl.set_state_response(s0, "OK")
ctrl.update_state(s0, next_success_id=s1, retry_count=5, timeout_sec=2)
print(ctrl.get_previous_states(s1))          # -> [0]

save_project_json(ctrl.project, "demo_project.json")
export_project_binary(ctrl.project, "gsmConfig.bin")
print(estimate_binary_size(ctrl.project))    # per-section byte breakdown
```

Run from inside `GSMStudio/` (or add it to `sys.path`).

## Architecture

Classic layered MVC; the GUI is a thin shell over a Qt-free core:

```
GSMStudio/
├── main.py                          # Entry point: logging + app launch
├── requirements.txt
├── sample_projects/
│   └── firmware_gsm_commands.json   # Real firmware state machine, reverse-engineered
├── docs/
│   ├── USER_GUIDE.md                # Install/run guide + real-vs-stub matrix
│   └── TEST_SCENARIOS.md            # What each test proves
└── gsm_studio/
    ├── app/
    │   ├── application.py           # GsmStudioApplication (QApplication subclass)
    │   ├── models/                  # Pure dataclasses: project, state machine,
    │   │                            #   state/library/variable entries
    │   ├── controllers/
    │   │   └── project_controller.py  # THE single mutation surface — every edit
    │   │                              #   goes through here (dedup + undo/redo)
    │   ├── services/
    │   │   ├── project_service.py   # File I/O orchestration (JSON + binary)
    │   │   ├── undo_manager.py      # Command-pattern undo/redo stack
    │   │   └── autosave_service.py  # Exists + tested; not yet scheduled
    │   ├── importers/  exporters/   # JSON import/export
    │   ├── binary/                  # gsmConfig.bin (de)serializer, CRC32, constants
    │   └── views/                   # Qt widgets: main window, panels, state table
    │                                #   model, item delegates, center panel
    ├── resources/styles/
    │   └── dark_theme.qss           # Application-wide dark stylesheet
    └── tests/                       # 57 tests (backend + pytest-qt GUI tests)
```

Key design rules:

- **Models are Qt-free dataclasses.** JSON/binary I/O, validation, and size estimation all work headless.
- **All mutations flow through `ProjectController`**, which wraps each edit in a `Command` (do/undo pair) executed by `UndoManager` — so undo/redo and library deduplication behave identically no matter which view triggered the edit.
- **Views never touch the project directly** — the state table is a `QAbstractTableModel` (`state_table_model.py`) over the controller, with custom delegates for dropdown/checkbox cells.

## Running the tests

```
cd GSMStudio
py -m pytest gsm_studio/tests/ -v
```

57 tests currently pass:

- **Backend** (27): models, JSON round-trip, binary serialize/deserialize + CRC, services, undo manager.
- **State table model** (9): Qt model over the controller.
- **Controller library CRUD** (7): dedup, reference blocking.
- **GUI** (12, `pytest-qt`): click real buttons and drive the real `MainWindow`.

[docs/TEST_SCENARIOS.md](docs/TEST_SCENARIOS.md) documents what each test proves.

## Sample project

[sample_projects/firmware_gsm_commands.json](sample_projects/firmware_gsm_commands.json) is the actual ESP_Tracker GSM state machine, reverse-engineered from the `gsm_cmd[]` array in `gsm/gsm_commands.c`. Open it via **File → Open…** to browse the real firmware flow (note: array declaration order is used as ID order; seven unused `_modem_state` enum members with no array entry are omitted — see the file's `meta.description`).

## Current limitations (Phase 1)

The following are visible in the UI but not yet functional:

- **Move Up / Move Down** — state IDs are permanent; row reordering is not implemented (status message only).
- **Show Links** toggle — not wired to any highlighting.
- **Library CSV Import/Export** buttons — not wired.
- **Validate, Preview HTML, Export HTML Tree, Export Text Report, Generate** — Phase 2 features; status message only.
- **Left-nav view switching** — selection is tracked, but the center panel always shows the States table.
- **Autosave** — `AutosaveService` exists and is tested, but nothing triggers it on a timer yet.
