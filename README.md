# Nubby's Number Factory - Archipelago World

An [Archipelago](https://archipelago.gg) randomizer for *Nubby's Number Factory*. Randomization is save-native: a companion Python client reads and writes the game's own save files, and a patch to the game's `data.win` enforces the item, perk, zone and feature locks in-game.

## Downloads

Everything a player needs is on the [latest Release](../../releases/latest):

| File | What it's for |
|---|---|
| `nubbys_number_factory.apworld` | The Archipelago world and client |
| `NNF_AP_Patcher.exe` | Backs up and patches your game's `data.win` (Windows) |
| `nnf_poptracker_pack.zip` | Optional [PopTracker](https://github.com/black-sliver/PopTracker) pack |

## Setup

### 1. Back up your saves

Copy the whole `%LOCALAPPDATA%\NNF_FullVersion\` folder somewhere safe. (The client also takes a one-time backup of your pre-Archipelago save automatically - see "Reverting" below.)

### 2. Patch the game

1. Close the game.
2. Run `NNF_AP_Patcher.exe`. It finds the Steam install by itself; if it doesn't, click **Browse** and pick the game folder (the one with `NNF_FULLVERSION.exe`).
3. Click **Back up + Patch**. It saves your original `data.win` to `NNF_AP_Backup\` inside the game folder, patches the game and verifies the result.

The status line tells you where you stand:

- **base game (unpatched)** - click **Back up + Patch**.
- **patched for Archipelago** - you're done.
- **OLDER Archipelago patch** - a newer patch is available; click **Back up + Patch** to update.
- **unrecognised data.win** - usually a Steam game update. In Steam: right-click the game > Properties > Installed Files > **Verify integrity of game files**, then patch again. If that still says unrecognised, the game updated to a version this patcher doesn't know yet - check for a newer release.

Steam updates replace `data.win` with an unpatched one. If the game ever crashes right after an update, run the patcher again.

### 3. Install the apworld

Copy `nubbys_number_factory.apworld` into your Archipelago install's `custom_worlds` folder, then generate or join a game as usual. When updating, replace the old file and restart the Archipelago Launcher.

### 4. Connect the client

Launch **ArchipelagoLauncher.exe** and pick **Nubby's Number Factory Client**. Enter your server address and slot name like any other Archipelago client. The client starts the game for you once it's connected.

Each Archipelago game gets its own save slot (in `%LOCALAPPDATA%\NNF_FullVersion\AP_SaveSlots\`), so different multiworlds and your normal save never mix.

### 5. (Optional) PopTracker

Load `nnf_poptracker_pack.zip` in PopTracker and connect it to the same session.

## Reverting to a normal game

1. **Restore `data.win`**: run `NNF_AP_Patcher.exe` and click **Restore original**.
2. **Restore your saves**: in the client, run `/restore_vanilla`, then restart the game. Or copy your own backup from step 1 back into `%LOCALAPPDATA%\NNF_FullVersion\`.

## Client commands

- `/resync` - re-applies every item you've received. Use it if something you received seems to be missing.
- `/backup_now` - takes a save backup right away.
- `/new_run` - clears the in-progress run for the current room (keeps unlocks and progress). Restart the game afterwards.
- `/restore_vanilla` - restores your pre-Archipelago save.

## Repository layout

- `nubbys_number_factory/` - apworld source (items, locations, options, regions, and the client `NubbyClient.py`).
- `nubbys_number_factory.apworld` - the built apworld.
- `gml_patch/PatchApItemLockV30_MASTER.csx` - the [UndertaleModTool](https://github.com/UnderminersTeam/UndertaleModTool) script the patched `data.win` is built from.
- `patcher/` - source for `NNF_AP_Patcher.exe`. `patch_data/` holds one small binary delta per supported game build plus a manifest of hashes; see `patcher/README.md`.
- `poptracker_pack/` - the PopTracker pack (unzipped), and `poptracker_pack_generator/` - the script that generates it from the apworld.
- `tests/` - client tests (`python tests/test_client.py nubbys_number_factory`, likewise `test_roomkey.py` and `test_missing_trials.py`). They stub Archipelago and use a temporary save folder.

## Building it yourself

**apworld:** zip `nubbys_number_factory/` (folder included) together with `archipelago.json` at the top level, and name it `nubbys_number_factory.apworld`.

**Patched `data.win`:** uses UndertaleModCli 0.9.1.2.

1. Dump the vanilla game's code: `UndertaleModCli dump data.win -c UMT_DUMP_ALL -o <dump folder>`. The `.gml` files land in `<dump folder>\CodeEntries`. Use a fresh dump of the exact build you're patching.
2. Set `NNF_DECOMP_FOLDER` to that `CodeEntries` folder and run `UndertaleModCli load data.win -s gml_patch/PatchApItemLockV30_MASTER.csx -o data.win.patched`.
3. The script must keep LF line endings - its anchors are matched against the LF dump verbatim (`.gitattributes` enforces this).

**Patcher:** see `patcher/README.md` (`make_delta.py` adds a build's delta, then PyInstaller builds the exe).

**PopTracker pack:** `python poptracker_pack_generator/generate_poptracker_pack.py` rebuilds `poptracker_pack/`; zip its contents for release.
