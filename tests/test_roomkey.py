import asyncio, os, sys, types, tempfile, shutil

tmp = tempfile.mkdtemp(dir=r"F:\nnf_scratch")
os.environ["LOCALAPPDATA"] = tmp
for name in ("Utils", "NetUtils", "CommonClient"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["Utils"].async_start = lambda c: None
sys.modules["NetUtils"].ClientStatus = types.SimpleNamespace(CLIENT_GOAL=30)
cc = sys.modules["CommonClient"]
cc.CommonContext = object; cc.server_loop = None; cc.gui_enabled = False
cc.ClientCommandProcessor = object; cc.get_base_parser = None
sys.path.insert(0, sys.argv[1])
import NubbyClient as N
N._find_game_exe = lambda: None
N._game_already_running = lambda: False

ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
os.makedirs(N.SAVE_DIR); os.makedirs(N.SAVE_FOLDER)
prog = lambda goals, wins7, sv7: [{"SaveApGoalsReached": goals, "SaveApScore": 9, "SaveSvWins7": wins7, "SaveU_SV7": sv7, "SaveU_SV0": 0}]
live = lambda f="NUBBY_Progression_F.save": os.path.join(N.SAVE_DIR, f)
N._write_gm_json(live(), prog(0, 0, 1))
N._write_gm_json(live("NUBBY_NubbyTrials_F.save"), [{}])
N._write_gm_json(live("NUBBY_Progression2_F.save"), [{"SaveStars": 3}])
N._write_gm_json(live("NUBBY_Progression3_F.save"), [{}])
SEED, SLOT = "111222333", "Friend"
rd = lambda: N._active_room_dir()
goals = lambda: N._read_gm_json(live())[0]["SaveApGoalsReached"]

# 1. first connect creates the room
r1 = N.activate_room_save("archipelago.gg:40000", SEED, SLOT)
ok(r1.endswith("archipelago.gg_40000"), "first connect creates a room folder")
# player progresses
N._write_gm_json(live(), prog(70, 2, 1))
open(os.path.join(r1, "item_index.txt"), "w").write("50")
# 2. room wakes on a new port: same room, no wipe
r2 = N.activate_room_save("archipelago.gg:51234", SEED, SLOT)
ok(r2 == r1, "new port reuses the existing room folder")
ok(goals() == 70, f"live progress kept across port change (goals={goals()})")
ok(open(os.path.join(r1, "item_index.txt")).read() == "50", "item bookmark kept")
ok(N._read_json(os.path.join(r1, "manifest.json"))["server_address"] == "archipelago.gg:51234", "manifest address updated")
ok(len([d for d in os.listdir(N.SLOTS_DIR) if not d.startswith("_") and os.path.isdir(os.path.join(N.SLOTS_DIR, d))]) == 1, "no extra room folder created")

# 3. already-split room (what an older client left behind)
wiped = os.path.join(N.SLOTS_DIR, "archipelago.gg_60000")
shutil.copytree(r1, wiped)
N._write_json(os.path.join(wiped, "manifest.json"), {"server_address": "archipelago.gg:60000", "seed_name": SEED, "slot": SLOT})
N._write_gm_json(os.path.join(r1, "save", "NUBBY_Progression_F.save"), prog(70, 2, 1))  # real progress in old folder
N._write_json(os.path.join(r1, "unlocked_pool.json"), [5, 9])
N._write_json(os.path.join(wiped, "unlocked_pool.json"), [9, 12])
N._write_json(os.path.join(r1, "progress_baseline.json"), {"ap_goals_reached": 70})
N._write_json(os.path.join(wiped, "progress_baseline.json"), {"ap_goals_reached": 3})
open(os.path.join(wiped, "item_index.txt"), "w").write("20")
N._write_json(N.ACTIVE_ROOM_FILE, {"room_dir": wiped})        # wiped one is active
N._write_gm_json(live(), prog(3, 0, 1))                         # its live save: progress lost
r3 = N.activate_room_save("archipelago.gg:61111", SEED, SLOT)
ok(r3 == wiped, "keeps the active folder")
ok(goals() == 70 and N._read_gm_json(live())[0]["SaveSvWins7"] == 2, f"live save merged back up (goals={goals()})")
ok(N._read_gm_json(live())[0]["SaveApScore"] == 9, "score taken with its goal count")
ok(sorted(N._read_json(os.path.join(wiped, "unlocked_pool.json"))) == [5, 9, 12], "unlock lists unioned")
ok(open(os.path.join(wiped, "item_index.txt")).read() == "50", "item bookmark = furthest copy")
ok(N._read_json(os.path.join(wiped, "progress_baseline.json"))["ap_goals_reached"] == 3, "baseline takes the lower value (no hidden checks)")
ok(not os.path.exists(r1) and len(os.listdir(os.path.join(N.SLOTS_DIR, "_merged"))) == 1, "duplicate moved to _merged, not deleted")
ok(N._read_gm_json(os.path.join(wiped, "save", "NUBBY_Progression_F.save"))[0]["SaveApGoalsReached"] == 70, "room slot copy updated too")

# 4. a different seed still gets its own fresh room
r4 = N.activate_room_save("archipelago.gg:61111", "999", SLOT)
ok(r4 != wiped and goals() == 0, "different seed -> separate, freshly locked room")
shutil.rmtree(tmp, ignore_errors=True)
