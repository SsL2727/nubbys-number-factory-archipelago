"""Regression test: a player who has never played Nubby Trials has no
NUBBY_NubbyTrials_F.save. The client used to need that file to read ANY
progress, so it never sent a check. Optional argv[2]: a real AP_SaveSlots
room folder to replay (its save + progress_baseline.json)."""
import asyncio, os, sys, types, tempfile, shutil

tmp = tempfile.mkdtemp()
os.environ["LOCALAPPDATA"] = tmp
for name in ("Utils", "NetUtils", "CommonClient"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["Utils"].async_start = lambda c: None
sys.modules["NetUtils"].ClientStatus = types.SimpleNamespace(CLIENT_GOAL=30)


class CC:
    def __init__(self, a, p):
        self.locations_checked = set(); self.missing_locations = set(); self.checked_locations = set()
        self.server = None; self.exit_event = asyncio.Event()
cc = sys.modules["CommonClient"]
cc.CommonContext = CC; cc.server_loop = None; cc.gui_enabled = False
cc.ClientCommandProcessor = object; cc.get_base_parser = None
sys.path.insert(0, sys.argv[1])
import NubbyClient as N

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
os.makedirs(N.SAVE_DIR); os.makedirs(N.SAVE_FOLDER)
room = os.path.join(N.SLOTS_DIR, "room"); os.makedirs(room)
N._write_json(N.ACTIVE_ROOM_FILE, {"room_dir": room})

if len(sys.argv) > 2:
    src = sys.argv[2]
    shutil.copy(os.path.join(src, "save", "NUBBY_Progression_F.save"), N.SAVE_DIR)
    shutil.copy(os.path.join(src, "progress_baseline.json"), room)
else:
    N._write_gm_json(os.path.join(N.SAVE_DIR, "NUBBY_Progression_F.save"),
                     [{"SaveRestockMS0": 1, "SaveRestockMS1": 1, "SaveApGoalsReached": 2}])
    N._write_json(os.path.join(room, "progress_baseline.json"), N._zeroed_progress_baseline())
ok(not os.path.exists(os.path.join(N.SAVE_DIR, "NUBBY_NubbyTrials_F.save")), "no Nubby Trials save (never played)")
ok(N._read_progress_snapshot() is not None, "progress can still be read")

sent = []


class Ctx(N.NubbyContext):
    async def send_msgs(self, m): sent.append(m)
ctx = Ctx(None, None)
ctx.server = types.SimpleNamespace(socket=types.SimpleNamespace(closed=False))
expected = {N.BASE_ID + 500, N.BASE_ID + 501, N.BASE_ID + 1200, N.BASE_ID + 1201}
ctx.missing_locations = set(expected) | {N.BASE_ID + 1202}
asyncio.run(N._progress_tick(ctx))
got = set(sent[0][0]["locations"]) if sent else set()
ok(got == expected, f"sends Reach 1/2 Restocks + Reach 1/2 Points: {sorted(got)}")

# a save that exists but is mid-write must skip the tick, not read as zero
open(os.path.join(N.SAVE_DIR, "NUBBY_Progression_F.save"), "wb").write(b'[{"SaveApGo')
ok(N._read_progress_snapshot() is None, "half-written save -> tick skipped")
shutil.rmtree(tmp, ignore_errors=True)
