import asyncio, os, sys, types, json, tempfile, shutil

tmp = tempfile.mkdtemp(dir=r"F:\nnf_scratch")
os.environ["LOCALAPPDATA"] = tmp
for name in ("Utils", "NetUtils", "CommonClient"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["Utils"].async_start = lambda c: None
sys.modules["NetUtils"].ClientStatus = types.SimpleNamespace(CLIENT_GOAL=30)


class CC:
    def __init__(self, a, p):
        self.locations_checked = set(); self.missing_locations = set(); self.checked_locations = set()
        self.server = None; self.exit_event = asyncio.Event()
sys.modules["CommonClient"].CommonContext = CC
sys.modules["CommonClient"].server_loop = None
sys.modules["CommonClient"].gui_enabled = False
sys.modules["CommonClient"].ClientCommandProcessor = object
sys.modules["CommonClient"].get_base_parser = None
sys.path.insert(0, sys.argv[1])
import NubbyClient as N

os.makedirs(N.SAVE_DIR, exist_ok=True); os.makedirs(N.SAVE_FOLDER, exist_ok=True)
room = os.path.join(N.SLOTS_DIR, "room"); os.makedirs(room)
N._write_json(N.ACTIVE_ROOM_FILE, {"room_dir": room})
sent = []


class Ctx(N.NubbyContext):
    async def send_msgs(self, m): sent.append(m)
ctx = Ctx(None, None)
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)


def gm(path, obj): N._write_gm_json(path, obj)
prog = {f"SaveSvWins{i}": 0 for i in range(1, 12)}; prog["SaveApGoalsReached"] = 3
gm(os.path.join(N.SAVE_DIR, "NUBBY_Progression_F.save"), [prog])
gm(os.path.join(N.SAVE_DIR, "NUBBY_NubbyTrials_F.save"), [{}])
base = N._zeroed_progress_baseline(); base["ap_goals_reached"] = 3
N._write_json(os.path.join(room, "progress_baseline.json"), base)


async def main():
    # 1. disconnected: check detected, baseline advances, check kept pending
    prog["SaveApGoalsReached"] = 5; gm(os.path.join(N.SAVE_DIR, "NUBBY_Progression_F.save"), [prog])
    await N._progress_tick(ctx)
    pend = N._read_json(os.path.join(room, "pending_checks.json"))
    ok(pend == [N.BASE_ID + 1203, N.BASE_ID + 1204] and not sent, f"offline checks queued, nothing sent: {pend}")
    # 2. connect: pending sent
    ctx.server = types.SimpleNamespace(socket=types.SimpleNamespace(closed=False))
    ctx.missing_locations = {N.BASE_ID + 1203, N.BASE_ID + 1204, N.BASE_ID + 1205}
    await N._progress_tick(ctx)
    ok(len(sent) == 1 and sent[0][0]["locations"] == [N.BASE_ID + 1203, N.BASE_ID + 1204], "sent after reconnect")
    await N._progress_tick(ctx)
    ok(len(sent) == 1, "not re-sent immediately")
    # 3. server confirms -> cleared
    ctx.missing_locations = {N.BASE_ID + 1205}; ctx.checked_locations = {N.BASE_ID + 1203, N.BASE_ID + 1204}
    await N._progress_tick(ctx)
    ok(N._read_json(os.path.join(room, "pending_checks.json")) == [], "pending cleared once confirmed")
    # 4. shop purchase then round moves on before the poll
    ctx.missing_locations |= {N.BASE_ID + 1001}
    auto = os.path.join(N.SAVE_DIR, "NUBBY_AutoSave_F.save")
    gm(auto, [{"A_CurrentRound": 5, "A_AllPoints": 10}])
    await N._progress_tick(ctx)
    ok(N._read_json(os.path.join(room, "next_ap_offer.json")) == {"slot": 1} and os.path.exists(N.AP_ITEM_NAME_FILE), "offer slot 1 at round 5")
    open(N.ITEM_PURCHASED_SIGNAL_FILE, "w").write("1"); gm(auto, [{"A_CurrentRound": 6, "A_AllPoints": 12}])
    n = len(sent); await N._progress_tick(ctx)
    ok(len(sent) == n + 1 and sent[-1][0]["locations"] == [N.BASE_ID + 1001], "purchase survives the round advancing")
    ok(N._read_shop_state(room)["consumed"] == [1], "slot retired")
    # 5. score: unreadable autosave must not double count
    ctx.score_goal = 1000
    t1 = N._update_cumulative_score(room)
    open(auto, "wb").close()
    t2 = N._update_cumulative_score(room)
    gm(auto, [{"A_CurrentRound": 6, "A_AllPoints": 12}])
    t3 = N._update_cumulative_score(room)
    ok(t1 == t2 == t3 == 12, f"score stable across unreadable autosave: {t1},{t2},{t3}")
    os.remove(auto)
    import time; t = time.time(); N._read_current_round(); N._read_current_all_points()
    ok(time.time() - t < 0.05, "no retry sleeps when no run in progress")
    # 6. empty save not propagated / healed
    slot = os.path.join(room, "save"); N._copy_save_files(N.SAVE_DIR, slot)
    live = os.path.join(N.SAVE_DIR, "NUBBY_Progression_F.save"); good = open(live, "rb").read()
    open(live, "wb").close()
    N._copy_save_files(N.SAVE_DIR, slot)
    ok(open(os.path.join(slot, "NUBBY_Progression_F.save"), "rb").read() == good, "empty live save not copied over good slot copy")
    N._heal_empty_live_saves(slot)
    ok(open(live, "rb").read() == good, "empty live save healed from slot")
    # 7. watcher survives a throwing tick
    calls = []
    async def boom(c):
        calls.append(1)
        if len(calls) == 1: raise OSError("disk full")
        c.exit_event.set()
    N._progress_tick = boom; N.POLL_INTERVAL = 0.01
    await asyncio.wait_for(N.progress_watcher(ctx), 5)
    ok(len(calls) == 2, "watcher keeps running after an exception")
    # 8. resync replay doesn't double bonuses / refire traps; gap triggers sync
    N._queue_bonus(room, "money", 5)
    N._reset_bonus_totals(room); N._queue_bonus(room, "money", 5, apply_now=False)
    ok(N._read_json(os.path.join(room, "bonus_totals.json"))["money"] == 5, "bonus total rebuilt, not doubled")
    open(N._item_index_path(), "w").write("2"); ctx.syncing = False
    await ctx._handle_package("ReceivedItems", {"index": 5, "items": [[N.BASE_ID + 3000, 0, 0, 0]]})
    ok(ctx.syncing and open(N._item_index_path()).read() == "2", "index gap -> resync requested, bookmark untouched")
    await ctx._handle_package("ReceivedItems", {"index": 0, "items": [[N.BASE_ID + 3000, 0, 0, 0]] * 3})
    ok(N._read_json(os.path.join(room, "bonus_totals.json"))["money"] == 10 and open(N._item_index_path()).read() == "3", "only the unseen item applied after resync")

asyncio.run(main())
shutil.rmtree(tmp, ignore_errors=True)
