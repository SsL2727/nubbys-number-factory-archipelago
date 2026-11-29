"""Nubby's Number Factory - Archipelago Patcher.

Backs up the base game's data.win, then applies the Archipelago patch to it.
GUI by default; CLI with --status / --patch / --restore / --game-dir.
Works from any machine: needs only the game install, no other tools.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import deltalib

APP_NAME = "Nubby's Number Factory - Archipelago Patcher"
STEAM_APPID = "3191030"
GAME_EXE = "NNF_FULLVERSION.exe"
BACKUP_DIR_NAME = "NNF_AP_Backup"


def resource_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "patch_data")


def load_manifest():
    with open(os.path.join(resource_dir(), "manifest.json"), encoding="utf-8") as f:
        return json.load(f)


# ── locating the game ───────────────────────────────────────────────────────
def _steam_roots():
    roots = []
    if os.name == "nt":
        try:
            import winreg
            for hive, key, val in (
                (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
            ):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        roots.append(winreg.QueryValueEx(k, val)[0])
                except OSError:
                    pass
        except ImportError:
            pass
        for env in ("ProgramFiles(x86)", "ProgramFiles"):
            p = os.environ.get(env)
            if p:
                roots.append(os.path.join(p, "Steam"))
    else:
        home = os.path.expanduser("~")
        roots += [os.path.join(home, ".steam", "steam"),
                  os.path.join(home, ".local", "share", "Steam")]
    return [os.path.normpath(r) for r in roots if r and os.path.isdir(r)]


def _library_folders(steam_root):
    libs = [steam_root]
    vdf = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
    try:
        with open(vdf, encoding="utf-8", errors="replace") as f:
            for m in re.finditer(r'"path"\s+"([^"]+)"', f.read()):
                libs.append(os.path.normpath(m.group(1).replace("\\\\", "\\")))
    except OSError:
        pass
    return libs


def find_game_dir():
    """Return the install folder containing the game exe, or None."""
    seen = set()
    for root in _steam_roots():
        for lib in _library_folders(root):
            if lib.lower() in seen:
                continue
            seen.add(lib.lower())
            apps = os.path.join(lib, "steamapps")
            installdir = "Nubby's Number Factory"
            try:
                with open(os.path.join(apps, f"appmanifest_{STEAM_APPID}.acf"),
                          encoding="utf-8", errors="replace") as f:
                    m = re.search(r'"installdir"\s+"([^"]+)"', f.read())
                    if m:
                        installdir = m.group(1)
            except OSError:
                pass
            cand = os.path.join(apps, "common", installdir)
            if os.path.isfile(os.path.join(cand, GAME_EXE)):
                return cand
    return None


def is_game_dir(path):
    return bool(path) and os.path.isfile(os.path.join(path, GAME_EXE)) \
        and os.path.isfile(os.path.join(path, "data.win"))


def game_running():
    if os.name != "nt":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}"],
                             capture_output=True, text=True, timeout=15,
                             creationflags=0x08000000)
        return GAME_EXE.lower() in out.stdout.lower()
    except Exception:
        return False


# ── core operations ─────────────────────────────────────────────────────────
class PatchError(Exception):
    pass


def _entry(build):
    return build["files"][0]


def _find_build(manifest, h, key):
    for b in manifest["builds"]:
        if _entry(b)[key] == h:
            return b
    return None


def backup_paths(game_dir):
    d = os.path.join(game_dir, BACKUP_DIR_NAME)
    return d, os.path.join(d, "data.win")


def get_status(game_dir, manifest, log=print):
    """state: vanilla|patched|outdated|unknown; build: matching manifest build
    (or None); backup_build: build the verified backup belongs to (or None).
    "outdated" = an earlier version of this Archipelago patch."""
    live = os.path.join(game_dir, "data.win")
    log("Checking game files...")
    h = deltalib.sha256_file(live)
    _, bk = backup_paths(game_dir)
    backup_build = None
    if os.path.isfile(bk):
        bh = deltalib.sha256_file(bk)
        backup_build = _find_build(manifest, bh, "vanilla_sha256")
    build = _find_build(manifest, h, "vanilla_sha256")
    state = "vanilla" if build else None
    if not build:
        build = _find_build(manifest, h, "patched_sha256")
        state = "patched" if build else "unknown"
        if not build:
            for b in manifest["builds"]:
                if h in _entry(b).get("superseded_patched_sha256", []):
                    state = "outdated"
    return {"state": state, "build": build, "has_backup": backup_build is not None,
            "backup_build": backup_build, "hash": h}


def free_space(path):
    return shutil.disk_usage(path).free


def create_backup(game_dir, manifest, log=print, full=False, full_dest=None):
    """Back up the pristine data.win (only ever stores a verified vanilla copy)."""
    live = os.path.join(game_dir, "data.win")
    bdir, bk = backup_paths(game_dir)
    os.makedirs(bdir, exist_ok=True)
    existing = None
    if os.path.isfile(bk):
        existing = _find_build(manifest, deltalib.sha256_file(bk), "vanilla_sha256")
    live_build = _find_build(manifest, deltalib.sha256_file(live), "vanilla_sha256")
    if live_build and existing is not live_build:
        # Live file is a (possibly newer) pristine build: it supersedes any older backup.
        e = _entry(live_build)
        need = e["vanilla_size"] * 2
        if free_space(bdir) < need:
            raise PatchError("Not enough free disk space for the backup.")
        log(f"Backing up original data.win (game build {live_build['label']})...")
        tmp = bk + ".tmp"
        shutil.copyfile(live, tmp)
        if deltalib.sha256_file(tmp) != e["vanilla_sha256"]:
            os.remove(tmp)
            raise PatchError("Backup copy failed verification. Nothing was changed.")
        os.replace(tmp, bk)
        with open(os.path.join(bdir, "backup_info.json"), "w", encoding="utf-8") as f:
            json.dump({"created": time.strftime("%Y-%m-%d %H:%M:%S"), "build": live_build["label"],
                       "sha256": e["vanilla_sha256"], "file": "data.win"}, f, indent=2)
        log(f"Backup saved: {bk}")
    elif existing:
        log("A verified backup already exists - keeping it.")
    else:
        raise PatchError(
            "Your current data.win is not an unmodified, supported version of the base game, "
            "so it can't be saved as a backup. In Steam: right-click the game > Properties > "
            "Installed Files > Verify integrity of game files, then run this again. "
            "(If the game just updated, a new patcher release may be needed.)")
    if full:
        dest = full_dest or (game_dir.rstrip("\\/") + " - Full Backup")
        full_copy(game_dir, dest, manifest, log)


def full_copy(game_dir, dest, manifest, log=print):
    """Copy the whole game folder (base game). data.win is taken from the verified backup."""
    _, bk = backup_paths(game_dir)
    total = 0
    for r, ds, fs in os.walk(game_dir):
        ds[:] = [d for d in ds if d != BACKUP_DIR_NAME]
        for f in fs:
            total += os.path.getsize(os.path.join(r, f))
    os.makedirs(dest, exist_ok=True)
    if free_space(dest) < total + (64 << 20):
        raise PatchError(f"Not enough free space for a full copy (~{total >> 20} MB needed).")
    log(f"Copying full game folder (~{total >> 20} MB) to {dest} ...")
    for r, ds, fs in os.walk(game_dir):
        ds[:] = [d for d in ds if d != BACKUP_DIR_NAME]
        rel = os.path.relpath(r, game_dir)
        os.makedirs(os.path.join(dest, rel), exist_ok=True)
        for f in fs:
            src = os.path.join(r, f)
            if rel == "." and f == "data.win" and os.path.isfile(bk):
                src = bk  # always store the pristine one
            shutil.copy2(src, os.path.join(dest, rel, f))
    log("Full backup complete.")


def apply_patch(game_dir, manifest, log=print, progress=None):
    live = os.path.join(game_dir, "data.win")
    _, bk = backup_paths(game_dir)
    if game_running():
        raise PatchError("The game is running. Close it and try again.")
    st = get_status(game_dir, manifest, log)
    if st["state"] == "patched":
        log("Already patched - nothing to do.")
        return
    if st["state"] == "outdated" and not st["has_backup"]:
        raise PatchError(
            "Your game has an older version of the Archipelago patch, and there is no "
            "backup of the original to rebuild from.\n"
            "Fix: in Steam, right-click the game > Properties > Installed Files > "
            "Verify integrity of game files, then run this again.")
    if st["state"] in ("unknown", "outdated"):
        if not st["has_backup"]:
            raise PatchError(
                "Your data.win is not a version this patcher supports (the game may have "
                "updated, or something else modified it).\n"
                "Fix: in Steam, right-click the game > Properties > Installed Files > "
                "Verify integrity of game files, then run this again.\n"
                "If that doesn't help, the game updated again and this patcher needs a new release.")
        if st["state"] == "outdated":
            log("Older Archipelago patch found; updating it from your verified backup.")
        else:
            log("Current data.win is unrecognised; rebuilding from your verified backup.")
        source, build = bk, st["backup_build"]
    else:
        create_backup(game_dir, manifest, log)
        source, build = live, st["build"]
    e = _entry(build)
    need = e["patched_size"] + (16 << 20)
    if free_space(game_dir) < need:
        raise PatchError("Not enough free disk space to patch.")
    tmp = os.path.join(game_dir, "data.win.nnf_tmp")
    log(f"Applying patch for game build {build['label']}...")
    try:
        h = deltalib.apply_delta(source, os.path.join(resource_dir(), e["delta"]), tmp,
                                 progress=progress)
        if h != e["patched_sha256"]:
            raise PatchError("Patched file failed verification. Your game was NOT modified.")
        if game_running():
            raise PatchError("The game was started during patching. Close it and retry.")
        os.replace(tmp, live)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    log("Patch applied and verified. You're ready to play with Archipelago.")


def restore_original(game_dir, manifest, log=print):
    live = os.path.join(game_dir, "data.win")
    _, bk = backup_paths(game_dir)
    if game_running():
        raise PatchError("The game is running. Close it and try again.")
    build = None
    if os.path.isfile(bk):
        build = _find_build(manifest, deltalib.sha256_file(bk), "vanilla_sha256")
    if not build:
        raise PatchError("No valid backup found. Use Steam's 'Verify integrity of game "
                         "files' to restore the original.")
    e = _entry(build)
    tmp = live + ".nnf_tmp"
    shutil.copyfile(bk, tmp)
    if deltalib.sha256_file(tmp) != e["vanilla_sha256"]:
        os.remove(tmp)
        raise PatchError("Backup failed verification; game left unchanged.")
    os.replace(tmp, live)
    log("Original game restored from backup.")


# ── GUI ─────────────────────────────────────────────────────────────────────
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    manifest = load_manifest()
    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("640x480")
    pad = {"padx": 10, "pady": 4}

    path_var = tk.StringVar(value=find_game_dir() or "")
    status_var = tk.StringVar(value="")
    full_var = tk.BooleanVar(value=False)

    ttk.Label(root, text="Game folder (contains NNF_FULLVERSION.exe):").pack(anchor="w", **pad)
    row = ttk.Frame(root)
    row.pack(fill="x", **pad)
    ttk.Entry(row, textvariable=path_var).pack(side="left", fill="x", expand=True)

    def browse():
        d = filedialog.askdirectory(title="Select the Nubby's Number Factory folder")
        if d:
            path_var.set(os.path.normpath(d))
            refresh()
    ttk.Button(row, text="Browse...", command=browse).pack(side="left", padx=(6, 0))

    ttk.Label(root, textvariable=status_var, font=("Segoe UI", 10, "bold")).pack(anchor="w", **pad)
    ttk.Checkbutton(
        root, variable=full_var,
        text="Also make a full copy of the whole base game folder (large, optional)"
    ).pack(anchor="w", **pad)

    btns = ttk.Frame(root)
    btns.pack(fill="x", **pad)
    b_backup = ttk.Button(btns, text="Back up base game")
    b_patch = ttk.Button(btns, text="Back up + Patch")
    b_restore = ttk.Button(btns, text="Restore original")
    for b in (b_backup, b_patch, b_restore):
        b.pack(side="left", padx=(0, 6))

    bar = ttk.Progressbar(root, mode="determinate", maximum=1.0)
    bar.pack(fill="x", **pad)
    logbox = tk.Text(root, height=14, state="disabled", wrap="word")
    logbox.pack(fill="both", expand=True, **pad)

    def log(msg):
        def w():
            logbox.configure(state="normal")
            logbox.insert("end", msg + "\n")
            logbox.see("end")
            logbox.configure(state="disabled")
        root.after(0, w)

    def set_progress(v):
        root.after(0, lambda: bar.configure(value=v))

    def set_busy(busy):
        for b in (b_backup, b_patch, b_restore):
            b.configure(state="disabled" if busy else "normal")

    def refresh():
        d = path_var.get().strip()
        if not is_game_dir(d):
            status_var.set("Game not found - click Browse and pick the game folder.")
            set_busy(True)
            return
        set_busy(False)

        def work():
            try:
                st = get_status(d, manifest, lambda m: None)
                text = {"vanilla": "Status: base game (unpatched)",
                        "patched": "Status: patched for Archipelago",
                        "outdated": "Status: OLDER Archipelago patch - click Back up + Patch to update",
                        "unknown": "Status: unrecognised data.win (game updated or modified)"}[st["state"]]
                text += "  |  Backup: " + ("yes" if st["has_backup"] else "none")
                root.after(0, lambda: status_var.set(text))
            except Exception as ex:
                msg = f"Could not read game files: {ex}"
                root.after(0, lambda: status_var.set(msg))
        threading.Thread(target=work, daemon=True).start()

    def run(fn, done_msg=None):
        d = path_var.get().strip()
        if not is_game_dir(d):
            messagebox.showerror(APP_NAME, "Select a valid game folder first.")
            return
        set_busy(True)
        set_progress(0)

        def work():
            try:
                fn(d)
                if done_msg:
                    root.after(0, lambda: messagebox.showinfo(APP_NAME, done_msg))
            except PatchError as ex:
                msg = str(ex)
                log("ERROR: " + msg)
                root.after(0, lambda: messagebox.showerror(APP_NAME, msg))
            except Exception as ex:
                msg = f"Unexpected error: {ex!r}"
                log("ERROR: " + msg)
                root.after(0, lambda: messagebox.showerror(APP_NAME, msg))
            finally:
                set_progress(0)
                root.after(0, refresh)
        threading.Thread(target=work, daemon=True).start()

    def full_dest(d):
        if not full_var.get():
            return None
        return filedialog.askdirectory(title="Choose where to put the full copy") or None

    def on_backup():
        want_full = full_var.get()
        dest = None
        if want_full:
            dest = filedialog.askdirectory(title="Choose an (empty) folder for the full copy")
            if not dest:
                return
        run(lambda d: create_backup(d, manifest, log, full=want_full, full_dest=dest),
            "Backup complete.")

    def on_patch():
        want_full = full_var.get()
        dest = None
        if want_full:
            dest = filedialog.askdirectory(title="Choose an (empty) folder for the full copy")
            if not dest:
                return

        def go(d):
            create_backup_if_possible(d, want_full, dest)
            apply_patch(d, manifest, log, set_progress)

        def create_backup_if_possible(d, full, dst):
            st = get_status(d, manifest, log)
            if st["state"] == "vanilla" or full:
                create_backup(d, manifest, log, full=full, full_dest=dst)
        run(go, "Patch complete! You can launch the game.")

    def on_restore():
        if messagebox.askyesno(APP_NAME, "Restore the original (unpatched) game from backup?"):
            run(lambda d: restore_original(d, manifest, log), "Original game restored.")

    b_backup.configure(command=on_backup)
    b_patch.configure(command=on_patch)
    b_restore.configure(command=on_restore)

    log(f"Patch version {manifest['patch_version']}")
    refresh()
    root.mainloop()


# ── CLI ─────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description=APP_NAME)
    ap.add_argument("--game-dir", help="Game folder (auto-detected from Steam if omitted)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true")
    g.add_argument("--backup", action="store_true", help="Back up the base game only")
    g.add_argument("--patch", action="store_true", help="Back up, then patch")
    g.add_argument("--restore", action="store_true", help="Restore the original from backup")
    ap.add_argument("--full-backup", metavar="DEST", nargs="?", const="",
                    help="Also copy the entire game folder (optionally to DEST)")
    args = ap.parse_args()

    if not (args.status or args.backup or args.patch or args.restore):
        return run_gui()

    manifest = load_manifest()
    d = args.game_dir or find_game_dir()
    if not is_game_dir(d):
        print("Game folder not found. Pass --game-dir.")
        return 2
    print(f"Game folder: {d}")
    try:
        if args.status:
            st = get_status(d, manifest)
            print(f"State: {st['state']}; verified backup: {st['has_backup']}")
        elif args.backup:
            create_backup(d, manifest, full=args.full_backup is not None,
                          full_dest=args.full_backup or None)
        elif args.patch:
            st = get_status(d, manifest)
            if st["state"] == "vanilla" or args.full_backup is not None:
                create_backup(d, manifest, full=args.full_backup is not None,
                              full_dest=args.full_backup or None)
            apply_patch(d, manifest)
        elif args.restore:
            restore_original(d, manifest)
    except PatchError as ex:
        print("ERROR:", ex)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
