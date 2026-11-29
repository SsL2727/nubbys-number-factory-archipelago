# NNF Archipelago Patcher

**For players:** run `NNF_AP_Patcher.exe` (no install, no Python/.NET needed).
It finds your Steam copy automatically (or use Browse), then:

- **Back up base game** – saves a verified copy of the original `data.win` to `NNF_AP_Backup\` in the game folder. Optional checkbox also copies the whole game folder.
- **Back up + Patch** – backs up (only if the file is verified unmodified), applies the patch, verifies the result by SHA-256. Your game is only replaced if the result is exact.
- **Restore original** – puts the backed-up `data.win` back.

Close the game first. If you see "unrecognised data.win", Steam probably updated the game or another mod changed it: use Steam > Properties > Installed Files > *Verify integrity*, then run again (if the game itself updated, a new patcher release is needed).

CLI: `NNF_AP_Patcher.exe --status | --backup | --patch | --restore [--game-dir PATH] [--full-backup [DEST]]`

The patch is a ~200 KB binary delta, so no game assets are redistributed.

## Supported game builds
Steam builds **25109973** (v1.4.7.5) and **26413919** (v1.4.7.6, Nov 2026). Each build has its own delta; the patcher picks the right one by hash.

## For the maintainer (when Steam updates the game)
1. Copy the new pristine `data.win` aside (`data.win.vanilla_<build>`), dump it: `UndertaleModCli dump <file> -c UMT_DUMP_ALL -o <dir>` (use `<dir>\CodeEntries`).
2. Run the master script against it - **with `NNF_DECOMP_FOLDER` pointing at the NEW dump** (the script rewrites whole code entries like `obj_GAME_Create_0` from that dump, so a stale dump silently reverts the update):
   `UndertaleModCli load <vanilla> -s ..\gml_patch\PatchApItemLockV30_MASTER.csx -o <patched>`
3. `python make_delta.py <vanilla> <patched> <build id> <patch version>` (adds the build; keeps older ones; self-verifies).
4. `python -m PyInstaller --onefile --windowed --name NNF_AP_Patcher --add-data "<abs>\patch_data;patch_data" --paths . nnf_patcher.py`

The modding CLI is UndertaleModTool 0.9.1.2 (`UTMT_CLI_v0.9.1.2-Windows.zip` from the UnderminersTeam/UndertaleModTool releases). Keep `PatchApItemLockV30_MASTER.csx` with LF line endings: its anchors are matched verbatim against the LF dump, so a CRLF copy fails with 'anchor not found'. After a rebuild, `UndertaleModCli dump <patched>` and diff the `CodeEntries` against the vanilla dump to confirm only the intended entries changed. Re-running `make_delta.py` for a build records the previous patch's hash, so the patcher reports that install as an older patch and updates it from the backup.

Client checks: `python tests/test_client.py nubbys_number_factory` (from the repo root; stubs Archipelago, uses a temp save folder).

Patch scripts must never read a save/struct field or global that a fresh install lacks (GML throws; `??` does not help) - guard with `variable_struct_exists` / initialise globals unconditionally.
