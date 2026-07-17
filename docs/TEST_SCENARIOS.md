# GSM State Machine Studio — Test Scenarios

## 1. Automated test suite (57 tests, all passing)

Run with:
```
cd GSMStudio
py -m pytest gsm_studio/tests/ -v
```

### `test_models.py` — domain model (Section 1.2)

| Scenario | What it proves |
|---|---|
| `test_entry_library_deduplicates_by_value` | Typing the same Command/Response/Operation/Response-Check string twice reuses the existing library ID instead of creating a duplicate |
| `test_entry_library_ids_are_never_reused` | Removing an entry then re-adding the same string gets a **new** ID — old references never silently repoint |
| `test_variable_library_dedup_by_name` | Re-declaring a variable by name doesn't overwrite its existing value |
| `test_state_machine_previous_states_computed` | "Previous State" is correctly derived by scanning `next_success_id`/`next_failure_id` across all states — including a state whose failure path points to itself |
| `test_state_machine_ids_are_permanent_across_removal` | State IDs are never reused after deletion, per spec ("State IDs are permanent identifiers") |
| `test_gsm_project_instantiation_and_find_references` | `GsmProject.find_state_references()` correctly finds every state using a given library entry |

### `test_binary.py` — `gsmConfig.bin` (Section 1.3)

| Scenario | What it proves |
|---|---|
| `test_round_trip_preserves_libraries_and_state_fields` | Serialize → deserialize reproduces every command/response string and every state field (IDs, retry/timeout/delay, flags) exactly |
| `test_header_reports_correct_counts` | Header's command/response/state counts match the actual project contents |
| `test_corrupted_payload_fails_crc_check` | Flipping one byte in the payload makes the CRC32 check fail on load — corruption is detected, not silently accepted |
| `test_bad_magic_number_is_rejected` | A file that isn't a `gsmConfig.bin` (wrong magic number) is rejected outright |
| `test_out_of_range_id_raises_serialization_error` | A command ID that can't fit in the 16-bit binary field (≥ 0xFFFF) raises instead of silently truncating |

### `test_json_io.py` — JSON project format (Section 1.4)

| Scenario | What it proves |
|---|---|
| `test_json_round_trip_preserves_everything` | Export → import preserves metadata, all five libraries, variables, and every state field **including names** (which the binary format can't preserve) |
| `test_json_output_is_human_readable_and_versioned` | Exported JSON has the documented `meta`/`libraries`/`state_machine` structure with a schema version |
| `test_import_rejects_malformed_json` | Garbage input raises a clear `JsonImportError` instead of an opaque exception |
| `test_import_rejects_missing_required_keys` | An empty/incomplete JSON document is rejected rather than producing a half-built project |

### `test_controller.py` — `ProjectController` (Section 1.5)

| Scenario | What it proves |
|---|---|
| `test_set_state_command_deduplicates_into_library` | Setting the same command string on two different states via the controller reuses one library entry |
| `test_undo_reverts_add_state` / `redo` | Undo removes a just-added state; redo brings it back |
| `test_undo_reverts_update_state_field` | Undo restores a field (e.g. `retry_count`) to its prior value; redo reapplies the change |
| `test_undo_reverts_delete_state_and_restores_fields` | Deleting a state and undoing it restores the state **with its edited field values intact**, not just a blank state |
| `test_new_command_clears_redo_stack` | Performing a new action after an undo discards the stale redo history (standard undo/redo semantics) |
| `test_get_previous_states_via_controller` | The controller's previous-state query matches the underlying model |
| `test_get_references_for_command_library` | "Find References" on a Command returns every state using it |
| `test_duplicate_state_clones_fields_with_new_id` | Duplicating a state copies every field (command, retry count, flags, ...) into a new state with a fresh ID and a `_COPY`-suffixed name |
| `test_undo_reverts_duplicate_state` | Undoing a duplicate removes exactly the cloned state, leaving the original untouched |
| `test_add_library_entry_creates_new_and_dedups_existing` | Adding a Command/Response/Operation/Response-Check from its library tab reuses an existing entry instead of duplicating |
| `test_undo_reverts_add_library_entry_only_if_it_was_new` | Undoing an "Add" that was actually a dedup-hit does **not** delete the pre-existing entry |
| `test_rename_library_entry_updates_value_keeps_id` | Editing a library entry's string keeps its ID (so existing state references stay valid) and undo restores the old string |
| `test_remove_library_entry_blocked_when_referenced` | Deleting a library entry still used by a state is refused (returns `False`, nothing is removed) |
| `test_remove_library_entry_succeeds_when_unreferenced_and_undo_restores_it` | Deleting an unreferenced entry succeeds, and undo brings back the exact same ID/value/description |
| `test_variable_add_update_remove_lifecycle` | A Variable can be added, its value updated, and removed end-to-end |
| `test_remove_variable_blocked_when_referenced` | Deleting a Variable still referenced as `{NAME}` inside a state's command/response text is refused |
| `test_get_references_for_variables_by_text_search` | "Find References" on a Variable finds states whose command/response text contains `{VARIABLE_NAME}` |

### `test_services.py` — file I/O and autosave (Section 1.5)

| Scenario | What it proves |
|---|---|
| `test_json_file_round_trip` | Save-to-disk / load-from-disk reproduces the project via real files (not just in-memory strings) |
| `test_binary_file_round_trip` | Same, for the `.bin` export/import path |
| `test_estimate_binary_size_matches_actual_file_size` | The live size estimate (for the nav panel) matches the byte count of the file actually written |
| `test_autosave_creates_incrementing_versions` | Successive autosaves create `History/v1.json`, `v2.json`, ... without overwriting prior versions |

### `test_state_table_model.py` — `StateTableModel` (Section 1.6)

| Scenario | What it proves |
|---|---|
| `test_row_and_column_counts` | The model reports the right number of rows/columns for the Qt view |
| `test_display_role_shows_command_string_after_edit` | The Command column displays the actual string, not a raw library ID |
| `test_set_data_on_command_column_creates_library_entry` | Typing a new command directly into a table cell creates the library entry through the controller (dedup enforced) |
| `test_set_data_on_name_column_updates_state` | Editing State Name writes through to the model |
| `test_set_data_next_success_resolves_state_reference` | Picking a "id — name" choice for Next Success correctly resolves back to the target state's integer ID |
| `test_prev_states_target_role_reflects_links` | The Prev States column's click-target role correctly lists every state pointing at a given row |
| `test_checkbox_column_toggles_restart_flag` | The Restart Module checkbox column reads/writes `restart_flag` correctly |
| `test_invalid_numeric_input_is_rejected` | Typing non-numeric text into Retry/Timeout/etc. is rejected (`setData` returns `False`) instead of crashing or corrupting the field |
| `test_row_for_state_id_and_state_at_row` | Row↔state-ID lookups used for navigation are correct |

### `test_main_window_ui.py` — real Qt widget interaction (Section 1.6, via `pytest-qt`)

These tests drive the actual `MainWindow` and click actual buttons/actions —
they exist specifically to prove the wiring works, not just the logic behind it.

| Scenario | What it proves |
|---|---|
| `test_add_state_button_adds_a_visible_row` | Clicking **＋ Add State** in the real window adds a real row to the real table |
| `test_selecting_row_updates_inspector` | Selecting a table row updates the real Inspector panel's State Name label |
| `test_delete_button_removes_selected_row` | Clicking **✖ Delete** with a row selected removes it |
| `test_duplicate_button_clones_selected_row` | Clicking **⧉ Duplicate** creates a second row named `..._COPY` |
| `test_undo_redo_actions_reflect_real_add_state` | The Undo/Redo `QAction`s are disabled/enabled correctly and clicking them actually undoes/redoes an Add State |
| `test_inspector_hyperlink_click_navigates_and_selects_row` | Clicking the Inspector's "Next Success" hyperlink label (real mouse click) selects and scrolls to the target row in the table |
| `test_library_add_button_creates_command_entry` | Clicking the COMMANDS tab's **＋ Add** button (with the text-input dialog mocked) creates a real library entry |
| `test_library_delete_button_removes_unreferenced_command` | Clicking **✖ Delete** on a selected, unreferenced library row actually removes it |
| `test_library_delete_button_blocked_when_command_is_referenced` | Clicking **✖ Delete** on a library row still used by a state shows a warning dialog and leaves the entry untouched |
| `test_library_edit_button_renames_response_entry` | Clicking **✎ Edit** on the RESPONSES tab renames the entry in place |
| `test_library_add_button_creates_variable` | Clicking **＋ Add** on the VARIABLES tab (name + value dialogs mocked) creates a real variable |
| `test_save_then_open_round_trips_through_real_dialogs` | Triggering the real Save As/Open `QAction`s (with `QFileDialog` mocked to skip the OS file picker) writes and reloads a project through the actual menu commands |

## 2. Manual scenarios — current app

| # | Steps | Expected result |
|---|---|---|
| 1 | `py main.py` | Window opens, dark theme applied, no crash |
| 2 | Click **＋ Add State** a few times | Rows appear immediately in the table with default values |
| 3 | Double-click a State Name/Description/numeric cell, edit, Enter | Cell updates; Inspector (if that row is selected) reflects the new value |
| 4 | Double-click a Command/Response/Operation/Response Check cell, type a brand-new value, Enter | Cell shows the new value; the corresponding library tab at the bottom gains a new row with "Used In States" = 1 |
| 5 | Double-click the same cell on a different row, pick the value you just typed from the dropdown | Both rows now share one library entry — the tab's "Used In States" count becomes 2 |
| 6 | Double-click a Next Success/Next Failure cell, pick another state | Cell shows "id — name"; the target row's Prev States column gains this row's ID |
| 7 | Single-click (not double) a filled Next Success/Next Failure/Prev States cell | Table selects and scrolls to the referenced state; status bar confirms |
| 8 | Select a state, then click a hyperlink in the Inspector's Links section | Table selects/scrolls to that state; Inspector updates for the new selection |
| 9 | Toggle the Restart Module / Preemptive checkboxes in the table | State updates immediately |
| 10 | Ctrl+Z / Ctrl+Y after any edit | Change reverts/reapplies; toolbar Undo/Redo buttons enable/disable correctly |
| 11 | File → Save As…, then File → New, then File → Open… and reopen | Project (states, libraries, links) is fully restored |
| 12 | Import/Export menu → Export Binary…, then Import Binary… on the result | Round-trips states and libraries; state names come back as `STATE_<id>` (binary format doesn't store names — by design) |
| 13 | In any library tab, click **＋ Add**, type a new value | New row appears in that tab with "Used In States" = 0 |
| 14 | Select that row, click **✖ Delete** | Row disappears immediately (nothing referenced it) |
| 15 | Reference a library entry from a state (e.g. set a state's AT Command to it), then select that entry's row and click **✖ Delete** | A warning dialog appears; the entry is **not** deleted |
| 16 | Select a library row, click **✎ Edit**, change the value | Row updates in place; any state referencing it now shows the new string (same ID, no broken links) |
| 17 | Click **↑ Move Up** / **↓ Move Down** | Status bar explains this isn't implemented yet (no crash, no silent no-op) |
| 18 | Click **⛓ Show Links** | Button toggles visually; no highlighting occurs yet (known stub) |
| 19 | Click Validate / Preview / Export HTML Tree / Export Text Report / Generate | Status bar says "Not implemented yet" (Phase 2 features) |
| 20 | Resize window, close, relaunch | Window geometry/dock layout persists (QSettings) |

## 3. Not yet testable (deferred to later phases)

- Row reordering (Move Up/Down) — state IDs stay permanent by design; a
  separate display-order concept would be needed
- "Show Links" highlighting of incoming/outgoing connections in the table
- Library tab Import CSV / Export CSV buttons
- An "Operations" library tab in the UI (the bottom panel only has Commands/
  Responses/Response Checks/Variables tabs; Operations exists fully in the
  model/controller and is editable via a state row's dropdown, just not from
  its own tab)
- Left-nav switching the center panel to dedicated Commands/Responses/
  Operations/Response Checks/Variables views (spec explicitly allows
  "placeholder panels" here for Phase 1)
- Interactive graph, HTML tree export, text report export (Phase 2 per spec)
- Validation engine — duplicate/missing/circular/unreachable checks (Phase 2)
- Binary Analyzer, Binary Compare (Phase 2)
- Simulator (Phase 3)
- Autosave actually running on a timer (the service exists and is tested;
  nothing schedules it yet)
