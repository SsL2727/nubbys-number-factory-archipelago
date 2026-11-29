"""
Generates a real PopTracker pack for Nubby's Number Factory, reading item/
location data directly from the apworld's own items.py/locations.py (via
lightweight BaseClasses/Options stubs) so the pack can never drift out of
sync with the actual randomizer data.

PopTracker pack format + AP autotracking Lua API confirmed against:
- github.com/black-sliver/PopTracker doc/PACKS.md (manifest/items/locations/
  layouts schema)
- A real working AP-integrated pack (Cyb3RGER/minecraft_rando_tracker)
  scripts/autotracking.lua, for the exact Archipelago:AddItemHandler/
  AddLocationHandler/AddClearHandler + Tracker:FindObjectForCode pattern.
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STUB_DIR = os.path.join(HERE, "pack_gen_stubs")
# The apworld source is apworld_source/ in the dev folder and
# nubbys_number_factory/ in the GitHub repo.
APWORLD_DIR = next((p for p in (os.path.join(ROOT, "apworld_source"), os.path.join(ROOT, "nubbys_number_factory"))
                    if os.path.isdir(p)), os.path.join(ROOT, "nubbys_number_factory"))
ICONS_DIR = os.path.join(HERE, "poptracker_icons")
OUT_DIR = os.path.join(ROOT, "poptracker_pack")

sys.path.insert(0, STUB_DIR)

# locations.py does "from .items import ..." (a relative import), which
# requires items.py/locations.py to be loaded as submodules of a real
# package - but the package's own __init__.py pulls in much heavier AP
# framework deps (worlds.AutoWorld, Options, etc.) we don't want to stub
# just to read two data files. Register a bare stand-in package in
# sys.modules instead (skipping __init__.py entirely) and load items.py/
# locations.py into it directly via importlib, so their relative import
# resolves against our stand-in rather than the real package.
import importlib.util
import types

pkg = types.ModuleType("nubbys_number_factory")
pkg.__path__ = [APWORLD_DIR]
sys.modules["nubbys_number_factory"] = pkg

def load_submodule(modname, filename):
    spec = importlib.util.spec_from_file_location(
        f"nubbys_number_factory.{modname}", os.path.join(APWORLD_DIR, filename)
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"nubbys_number_factory.{modname}"] = mod
    spec.loader.exec_module(mod)
    return mod

I = load_submodule("items", "items.py")
L = load_submodule("locations", "locations.py")

if os.path.isdir(OUT_DIR):
    shutil.rmtree(OUT_DIR)
IMAGES_DIR = os.path.join(OUT_DIR, "images")
os.makedirs(IMAGES_DIR, exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, "items"), exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, "locations"), exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, "layouts"), exist_ok=True)
os.makedirs(os.path.join(OUT_DIR, "scripts"), exist_ok=True)

# ── Icon resolution ──────────────────────────────────────────────────────

# game_id -> exported sprite filename (matches items.py names to the
# earlier UndertaleModTool export - built by hand for the handful of
# items whose sprite name doesn't literally match a stripped/CamelCase
# version of the display name).
NAME_OVERRIDES = {
    "Item: Flame Thrower": "spr_I_FlameThrower",
    "Item: Finger Puppet": "spr_I_FingerPuppet",
    "Item: Snake": "spr_I_Snake",
    "Item: Pointer": "spr_I_Pointer",
    # Both confirmed via the actual obj_I_ProfPalmy/obj_I_Test2 game object's
    # OWN assigned sprite (UndertaleModLib GameObjects[...].Sprite), not
    # name-pattern guessing - "Professor Palmy" auto-strips to
    # "spr_I_ProfessorPalmy" which doesn't exist (real file abbreviates to
    # "Prof"), so it was silently falling through to the tier-fallback icon
    # instead of erroring. Test Item 2's real sprite name bears no
    # resemblance to its display name at all.
    "Item: Professor Palmy": "spr_I_ProfPalmy",
    "Item: Test Item 2": "spr_T2",
}

# No dedicated in-game sprites ever shipped for the six restored demo-
# exclusive perks (confirmed via a full sprite-chunk name sweep when they
# were built) - these instead use the actual perk art from the wiki
# itself (the user saved the 6 images and pointed at the folder; same
# images now imported as real sprites in data.win too). Without this,
# perk_icon_name()'s auto-derived candidate ("spr_Perk_TheGambleyPerk"
# etc.) wouldn't exist and everything would silently fall back to the
# generic MothEgg icon.
PERK_NAME_OVERRIDES = {
    "Perk: The Gambley Perk":  "spr_Perk_GambleyWiki",
    "Perk: The Jittery Perk":  "spr_Perk_JitteryWiki",
    "Perk: The Lucky Perk":    "spr_Perk_LuckyWiki",
    "Perk: The Rocky Perk":    "spr_Perk_RockyWiki",
    "Perk: The Wizardry Perk": "spr_Perk_WizardryWiki",
    "Perk: The Silly Perk":    "spr_Perk_SillyWiki",
}

TIER_ICON = {
    0: "spr_I_FaceRock",       # filler
    1: "spr_I_MothEgg",        # useful
    2: "spr_I_SpecialCapsule", # progression
    -1: "spr_I_MothEgg",
}

SUPERVISOR_ICONS = {
    1: "spr_SVPrev_Octopus", 2: "spr_SVPrev_TonyJr", 3: "spr_SVPrev_Goblin",
    4: "spr_SVPrev_Mutant", 5: "spr_SVPrev_Glass", 6: "spr_SVPrev_Hunter",
    7: "spr_SVPrev_Balogna", 8: "spr_SVPrev_Criminal", 9: "spr_SVPrev_CEO",
    10: "spr_SVPrev_Immortal", 11: "spr_SVPrev_Dwarf",
}


def slug(name):
    return "".join(c if c.isalnum() else "_" for c in name).strip("_")


def item_icon_name(item_name, data):
    if item_name in NAME_OVERRIDES:
        return NAME_OVERRIDES[item_name]
    stripped = item_name.split(": ", 1)[-1].replace(" ", "").replace("-", "")
    candidate = f"spr_I_{stripped}"
    if os.path.exists(os.path.join(ICONS_DIR, candidate + ".png")):
        return candidate
    return TIER_ICON.get(data.tier, "spr_I_MothEgg")


def perk_icon_name(perk_name):
    if perk_name in PERK_NAME_OVERRIDES:
        return PERK_NAME_OVERRIDES[perk_name]
    stripped = perk_name.split(": ", 1)[-1].replace(" ", "").replace("-", "")
    candidate = f"spr_Perk_{stripped}"
    if os.path.exists(os.path.join(ICONS_DIR, candidate + ".png")):
        return candidate
    return "spr_I_MothEgg"


copied_icons = set()


def copy_icon(sprite_name):
    if sprite_name in copied_icons:
        return f"images/{sprite_name}.png"
    src = os.path.join(ICONS_DIR, sprite_name + ".png")
    dst = os.path.join(IMAGES_DIR, sprite_name + ".png")
    if os.path.exists(src):
        shutil.copy2(src, dst)
    copied_icons.add(sprite_name)
    return f"images/{sprite_name}.png"


# ── manifest.json ────────────────────────────────────────────────────────

manifest = {
    "name": "Nubby's Number Factory",
    "game_name": "Nubby's Number Factory",
    "package_uid": "nubbys_number_factory",
    "package_version": "1.0.0",
    "platform": "generic",
    "author": "kali (apworld) / pack generated with Claude",
    "variants": {
        "standard": {
            "display_name": "Standard",
            "flags": ["ap"],
        }
    },
}
with open(os.path.join(OUT_DIR, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)

# ── items.json + item_mapping.lua ────────────────────────────────────────

items_json = []
item_mapping_lines = []  # [ap_item_id] = {"code", "type"}

def add_toggle(name, code, icon_sprite):
    img = copy_icon(icon_sprite)
    items_json.append({"name": name, "type": "toggle", "img": img, "codes": code})

def add_consumable(name, code, icon_sprite, max_qty=99):
    img = copy_icon(icon_sprite)
    items_json.append({
        "name": name, "type": "consumable", "img": img, "codes": code,
        "min_quantity": 0, "max_quantity": max_qty, "increment": 1, "decrement": 1,
    })

# Supervisor unlocks
for i in range(1, 12):
    name = f"Supervisor {i} Unlock"
    code = f"sv{i}"
    icon = SUPERVISOR_ICONS.get(i, "spr_SVPrev_Octopus")
    add_toggle(name, code, icon)
    ap_id = I.BASE_ID + i
    item_mapping_lines.append((ap_id, code, "toggle"))

# Shop items (all 71, including restored cut content)
for name, data in I.ITEM_ITEMS.items():
    code = f"item_{data.game_id}"
    icon = item_icon_name(name, data)
    add_toggle(name, code, icon)
    item_mapping_lines.append((data.code, code, "toggle"))

# Perks
for name, data in I.PERK_ITEMS.items():
    code = f"perk_{data.perk_id}"
    icon = perk_icon_name(name)
    add_toggle(name, code, icon)
    item_mapping_lines.append((data.code, code, "toggle"))

# Filler bonuses (consumable - stacks). Real dedicated icons instead of
# the generic MothEgg fallback: spr_NubbyLifeIcon is the game's own HUD
# life-count icon (an exact match for "Permanent Extra Life"), and
# spr_GoldCoinLrg is a real in-game gold coin sprite for "Permanent Coins".
# spr_I_Avocado matches "Permanent Item Rarity" for the same reason
# FILLER_ICON_OVERRIDES exists at all - it's built to work exactly like
# buying 2 Avocados (the item that really does grant +rarity odds in
# vanilla). "Permanent Board Shuffle" (works like a permanent JumbleCharge)
# has no matching in-game sprite in the exported icon set, so it falls
# through to the generic MothEgg icon like any other unmatched filler.
# "Filler: Nubby" (pure no-op, exists only to soak up extra pool slots) is
# deliberately NOT tracked here at all - removed per explicit user request,
# same "not something worth tracking" reasoning as the trap exclusion
# below.
FILLER_ICON_OVERRIDES = {
    "Permanent Coins":      "spr_GoldCoinLrg",
    "Permanent Extra Life": "spr_NubbyLifeIcon",
    "Permanent Item Rarity": "spr_I_Avocado",
}
for name, data in {**I.FILLER_ITEMS, **I.EXTRA_FILLER_ITEMS}.items():
    code = "bonus_" + slug(name).lower()
    icon = FILLER_ICON_OVERRIDES.get(name, "spr_I_MothEgg")
    add_consumable(name, code, icon)
    item_mapping_lines.append((data.code, code, "consumable"))

# Cosmetic (Tony Skin)
for name, data in I.COSMETIC_ITEMS.items():
    code = "tony_skin"
    add_toggle(name, code, "spr_SVPrev_Tony")
    item_mapping_lines.append((data.code, code, "toggle"))

# Progressive Zone Unlock. Confirmed-working structure given directly by
# the user (verified in-app) after two Lua-side approaches
# (initial_active_state, and before that a reactive onClear push) both
# failed to make zone 1 start unlocked - the actual fix is
# "initial_stage_idx" + "allow_disabled": false, declared here, with NO
# Lua-side handling needed at all (autotracking.lua's onClear/onItem treat
# this exactly like any other progressive item, no special-casing). The
# top-level "codes" also includes "zone_stage_0" alongside "zone_progressive"
# (comma-separated) per the confirmed-working reference - kept exactly as
# given rather than guessing at why.
zone_name = list(I.ZONE_ITEMS.keys())[0]
zone_data = I.ZONE_ITEMS[zone_name]
items_json.append({
    "name": zone_name,
    "type": "progressive",
    "codes": "zone_progressive, zone_stage_0",
    "initial_stage_idx": True,
    "allow_disabled": False,
    "stages": [
        # Cropped from the game's own zone-1..5 background art (spr_ZoneBG_*,
        # confirmed against obj_LvlMGMT_Draw_0's global.Zone switch for the
        # correct zone-number -> background mapping) instead of generic
        # unrelated capsule/wand item icons.
        {"img": copy_icon("spr_ZoneBG_Factory_icon"), "codes": "zone_stage_0", "name": "No zones unlocked"},
        {"img": copy_icon("spr_ZoneBG_Stratosphere_icon"), "codes": "zone_stage_1", "name": "Zone 2 unlocked"},
        {"img": copy_icon("spr_ZoneBG_Moon_icon"), "codes": "zone_stage_2", "name": "Zone 3 unlocked"},
        {"img": copy_icon("spr_ZoneBG_SunTemple_icon"), "codes": "zone_stage_3", "name": "Zone 4 unlocked"},
        {"img": copy_icon("spr_ZoneBG_Galaxy_icon"), "codes": "zone_stage_4", "name": "Zone 5 unlocked"},
    ],
})
item_mapping_lines.append((zone_data.code, "zone_progressive", "progressive"))

# Feature locks
LOCK_ICONS = {
    # Both replaced with real dedicated in-game icons for the feature
    # itself (found via decompile sprite search + visual review), instead
    # of generic reused item sprites. spr_GrabATron (the big text logo) and
    # spr_ClawMachine (an incomplete empty glass-box frame, meant to be
    # composited with prize contents) were both checked and rejected as
    # not icon-shaped/self-contained - spr_TLIcon_GrabATron (the small
    # round-timeline claw icon) was the best complete option available.
    "Grab-A-Tron Unlock": "spr_TLIcon_GrabATron",
    "Black Market Unlock": "spr_BlackMarketBtn",
    "Cafe Nubby Unlock": "spr_I_HotPepper",
    # Nubby Trials has no small standalone logo asset in the game (its own
    # sign sprites are large torn-paper panels meant for dynamic zone-color
    # tinting, and render as a plain near-black rectangle without it) - the
    # closest self-contained, recognizable, feature-specific art is its own
    # "locked" signpost image (spr_NubbyTrialsLockedSign), which the game
    # itself displays for this exact feature before it's been unlocked.
    "Nubby Trials Unlock": "spr_NubbyTrialsLockedSign",
    # The actual in-game "CHALLENGES" wordmark/logo graphic.
    "Challenges Unlock": "spr_ChallengesTxt",
    # The exact button icon used by the game's own Freeze ability button.
    "Freeze Ability Unlock": "spr_FreezeItemBtn",
}
for name, data in I.LOCK_ITEMS.items():
    code = "lock_" + slug(name).lower()
    add_toggle(name, code, LOCK_ICONS.get(name, "spr_I_MothEgg"))
    item_mapping_lines.append((data.code, code, "toggle"))

# Traps intentionally NOT included - removed per user request (they're
# negative filler, not something worth tracking toward completion).

# ── "Checks" - round/restock/points/shop progress ────────────────────────
# Shown as plain toggle/consumable items rather than real PopTracker
# Locations. PopTracker only ever visually renders Location objects
# through a "map" layout (a real map image plus per-location pixel
# coordinates - confirmed against the PopTracker pack format doc; the
# full layout "type" enum is {container, dock, array, tabbed, group,
# item, itemgrid, map, layout, recentpins} - there is no plain checklist
# type at all). This game has no meaningful spatial map for these
# (they're round counters / a points total / shop-slot numbers, not
# places), and 500+ fake map pins would be both impractical to build and
# semantically wrong. So instead these are ordinary items.json entries
# (exactly like Shop Items/Perks above) and CHECK_MAPPING (a new, third
# Lua table alongside ITEM_MAPPING/LOCATION_MAPPING) drives them from
# onLocation instead of onItem - same (code, type) dispatch shape as
# ITEM_MAPPING, just triggered by a location being checked instead of an
# item being received. Round/Restock Milestones and the 14 fixed Shop
# slots get one toggle per check (small counts, fine as a grid); Points
# (up to 500 entries, per NNFOptions.points_check_count) is instead a
# single consumable counter that increments once per "Reach N Points"
# location - 500 individual toggle cells would be unusable clutter for
# what's really just a running total.
#
# Shop is exactly L.SHOP_LOCATIONS (14 generic "AP Item Purchase N"
# checks, one per real vanilla shop round - see locations.py) - NOT tied
# to any specific real shop item/perk the way the old, since-reworked
# design was (that design put a real vanilla item's own name/id in the
# location's identity at all, which doesn't reflect how Archipelago
# actually works: any item in the multiworld can be the reward at any
# check, shop-based or not).
check_mapping_lines = []  # [ap_location_id] = (code, type)

for name, data in L.ROUND_MILESTONE_LOCATIONS.items():
    code = f"round_ms_{name.split(' ')[-1]}"
    add_toggle(name, code, "spr_I_SpecialCapsule")
    check_mapping_lines.append((data.code, code, "toggle"))

for name, data in L.RESTOCK_MILESTONE_LOCATIONS.items():
    code = f"restock_ms_{name.split(' ')[1]}"
    add_toggle(name, code, "spr_I_MothEgg")
    check_mapping_lines.append((data.code, code, "toggle"))

for name, data in L.SHOP_LOCATIONS.items():
    code = f"shop_slot_{name.split(' ')[-1]}"
    add_toggle(name, code, "spr_I_SpecialCapsule")
    check_mapping_lines.append((data.code, code, "toggle"))

add_consumable("Points Checks", "points_progress", "spr_I_MothEgg", max_qty=L.MAX_POINTS_CHECKS)
for name, data in L.POINTS_LOCATIONS.items():
    check_mapping_lines.append((data.code, "points_progress", "consumable"))

# "Default Tony" (Supervisor 0) - locked by the randomizer (see
# _lock_progression_for_fresh_room's SaveU_SV0) but, unlike SV1-11, has no
# AP item or location at all (deliberately excluded from the randomized
# pool - see the "MAJOR correction" memory entry). Added here as a plain
# manually-clickable toggle with NO entry in ITEM_MAPPING, so it can never
# be touched by auto-tracking - the player just clicks it themselves once
# they've unlocked/found Tony some other way, purely for their own
# reference on the tracker.
items_json.append({
    "name": "Supervisor 0: Tony (Default)",
    "type": "toggle",
    "img": copy_icon("spr_SVPrev_Tony"),
    "codes": "sv0_default_tony",
})

with open(os.path.join(OUT_DIR, "items", "items.json"), "w", encoding="utf-8") as f:
    json.dump(items_json, f, indent=2)

# ── locations.json + location_mapping.lua ───────────────────────────────
# Location "codes" for Tracker:FindObjectForCode are the auto-generated
# "<Location Name>/<Section Name>" path (PopTracker convention for
# sections with no explicit code override - locations.json's schema has
# no "codes" field for sections the way items.json does for items).
# NOTE: this path-format assumption is not verified against the actual
# PopTracker app in this environment - flag clearly to the user as
# needing a real load-test.

locations_json = []
location_mapping_lines = []  # [ap_location_id] = {"code"}
# Separate from LOCATION_MAPPING (which only carries the generic section
# path used for AvailableChestCount) - maps a "Win Supervisor N" location's
# ap_id directly to N, so autotracking.lua can find that supervisor's own
# item (code "svN") and draw a gold border overlay on it once checked.
supervisor_win_mapping_lines = []  # [ap_location_id] = sv_index


def add_location_group(group_name, entries):
    """entries: list of (name, ap_id)"""
    children = []
    for name, ap_id in entries:
        children.append({"name": name, "sections": [{"name": name, "item_count": 1}]})
        location_mapping_lines.append((ap_id, f"{group_name}/{name}"))
    locations_json.append({"name": group_name, "children": children})


add_location_group("Supervisor Wins", [
    (f"Win Supervisor {i}", L.SUPERVISOR_LOCATIONS[f"Win Supervisor {i}"].code) for i in range(1, 12)
])
for i in range(1, 12):
    supervisor_win_mapping_lines.append((L.SUPERVISOR_LOCATIONS[f"Win Supervisor {i}"].code, i))
add_location_group("Challenges", [(n, d.code) for n, d in L.CHALLENGE_LOCATIONS.items()])
add_location_group("Nubby Trials", [(n, d.code) for n, d in L.NUBBY_TRIALS_LOCATIONS.items()])
# Round/Restock Milestones, Points, and Shop are NOT added as
# add_location_group() Locations - see the "Checks" section above (near
# the item definitions) for why: PopTracker never renders plain Location
# checklists, only map pins, and these have no meaningful map. They're
# tracked as items.json toggles/a consumable + CHECK_MAPPING instead.

with open(os.path.join(OUT_DIR, "locations", "locations.json"), "w", encoding="utf-8") as f:
    json.dump(locations_json, f, indent=2)

# ── Lua: item_mapping.lua / location_mapping.lua / autotracking.lua ──────

with open(os.path.join(OUT_DIR, "scripts", "item_mapping.lua"), "w", encoding="utf-8") as f:
    f.write("ITEM_MAPPING = {\n")
    for ap_id, code, typ in item_mapping_lines:
        f.write(f'    [{ap_id}] = {{"{code}", "{typ}"}},\n')
    f.write("}\n")

with open(os.path.join(OUT_DIR, "scripts", "location_mapping.lua"), "w", encoding="utf-8") as f:
    f.write("LOCATION_MAPPING = {\n")
    for ap_id, code in location_mapping_lines:
        f.write(f'    [{ap_id}] = {{"{code}"}},\n')
    f.write("}\n")

with open(os.path.join(OUT_DIR, "scripts", "check_mapping.lua"), "w", encoding="utf-8") as f:
    f.write("CHECK_MAPPING = {\n")
    for ap_id, code, typ in check_mapping_lines:
        f.write(f'    [{ap_id}] = {{"{code}", "{typ}"}},\n')
    f.write("}\n")

# Gold border overlay for completed (Win Supervisor N checked) supervisors
# - not tied to any items.json entry's own icon lookup, so copy it in
# explicitly rather than relying on the per-item copy_icon() calls above.
copy_icon("overlay_gold_border")

with open(os.path.join(OUT_DIR, "scripts", "supervisor_win_mapping.lua"), "w", encoding="utf-8") as f:
    f.write("SUPERVISOR_WIN_MAPPING = {\n")
    for ap_id, sv_index in supervisor_win_mapping_lines:
        f.write(f'    [{ap_id}] = {sv_index},\n')
    f.write("}\n")

autotracking_lua = '''-- Nubby's Number Factory PopTracker AP autotracking
-- Handler pattern confirmed against a real working AP pack
-- (Cyb3RGER/minecraft_rando_tracker/scripts/autotracking.lua).

ScriptHost:LoadScript("scripts/item_mapping.lua")
ScriptHost:LoadScript("scripts/location_mapping.lua")
ScriptHost:LoadScript("scripts/supervisor_win_mapping.lua")
ScriptHost:LoadScript("scripts/check_mapping.lua")

CUR_INDEX = -1
-- Caches each supervisor item's pristine (un-bordered) Icon the first time
-- onLocation reads it, so the gold-border overlay can always be baked from
-- the original image (never stacking overlay-on-overlay on a resync) and so
-- onClear can restore it exactly instead of guessing / nulling it out.
SV_ORIGINAL_ICON = {}

function onClear(slot_data)
    CUR_INDEX = -1
    for _, v in pairs(ITEM_MAPPING) do
        local obj = Tracker:FindObjectForCode(v[1])
        if obj then
            if v[2] == "toggle" then
                -- Do NOT touch .Icon here: JsonItem's Icon is set once from
                -- items.json at pack load and is never modified for regular
                -- items - only the supervisor items below ever get a gold-
                -- border overlay baked onto .Icon, and those are restored
                -- from SV_ORIGINAL_ICON below instead. Nulling .Icon
                -- unconditionally for every toggle item here was the v44
                -- regression that made every item icon disappear on
                -- connect/reset (JsonItem has no IconMods to safely no-op
                -- against - .Icon is the real image and nil means "none").
                obj.Active = false
            elseif v[2] == "progressive" then
                -- Not touching .Active here - matches a real working
                -- pack's own progressive-item pattern, and PopTracker
                -- handles the "not active" look automatically for any
                -- item that never sets it. zone_progressive's "starts
                -- unlocked" requirement is handled declaratively via its
                -- own initial_active_state in items.json instead (a Lua
                -- runtime push here was tried and confirmed NOT to work -
                -- state needs to be right from pack load, before onClear
                -- ever runs, not pushed reactively).
                obj.CurrentStage = 0
            elseif v[2] == "consumable" then
                obj.AcquiredCount = 0
            end
        end
    end
    for _, v in pairs(LOCATION_MAPPING) do
        local obj = Tracker:FindObjectForCode(v[1])
        if obj then
            obj.AvailableChestCount = 0
        end
    end
    -- Round/Restock Milestones, AP Shop Offers (toggles) and the single
    -- Points Checks consumable - see CHECK_MAPPING/onLocation below.
    for _, c in pairs(CHECK_MAPPING) do
        local obj = Tracker:FindObjectForCode(c[1])
        if obj then
            if c[2] == "consumable" then
                obj.AcquiredCount = 0
            else
                obj.Active = false
            end
        end
    end
    -- Strip any gold border left over from a previous run by restoring the
    -- cached pristine icon for every supervisor that has one.
    for sv_index, orig_icon in pairs(SV_ORIGINAL_ICON) do
        local sv_obj = Tracker:FindObjectForCode("sv" .. sv_index)
        if sv_obj then
            sv_obj.Icon = orig_icon
        end
    end
end

function onItem(index, item_id, item_name)
    if index <= CUR_INDEX then return end
    CUR_INDEX = index
    local v = ITEM_MAPPING[item_id]
    if not v then return end
    local obj = Tracker:FindObjectForCode(v[1])
    if not obj then return end
    if v[2] == "toggle" then
        obj.Active = true
    elseif v[2] == "progressive" then
        -- Matches a real working pack's own pattern: no .Active check at
        -- all, just advance the stage. v[3] is an optional per-mapping
        -- stage increment (defaults to 1 when absent, e.g. for an item
        -- that should count as multiple stages at once) - not currently
        -- used by anything in this pack, but supported for free.
        local inc = 1
        if v[3] then
            inc = v[3]
        end
        obj.CurrentStage = obj.CurrentStage + inc
    elseif v[2] == "consumable" then
        obj.AcquiredCount = obj.AcquiredCount + 1
    end
end

function onLocation(location_id, location_name)
    local v = LOCATION_MAPPING[location_id]
    if v then
        local obj = Tracker:FindObjectForCode(v[1])
        if obj then
            obj.AvailableChestCount = 1
        end
    end
    -- Round/Restock Milestones, AP Shop Offers, and Points Checks are
    -- tracked as items.json entries (see the "Checks" section in the
    -- generator), not real PopTracker Locations - PopTracker only ever
    -- visually renders Locations via a "map" layout, which this game has
    -- no meaningful equivalent of. CHECK_MAPPING drives them here exactly
    -- like ITEM_MAPPING drives onItem, just from a location check instead
    -- of a received item.
    local c = CHECK_MAPPING[location_id]
    if c then
        local cobj = Tracker:FindObjectForCode(c[1])
        if cobj then
            if c[2] == "consumable" then
                cobj.AcquiredCount = cobj.AcquiredCount + 1
            else
                cobj.Active = true
            end
        end
    end
    -- Gold border on a supervisor's own item icon once that supervisor's
    -- "Win Supervisor N" location has been checked (completed a run) -
    -- separate from the item's own unlock/Active state, which only means
    -- "selectable", not "beaten". overlay_gold_border.png is a plain
    -- gold picture-frame PNG with a transparent center.
    --
    -- NOTE: items declared in items.json (like these "toggle" supervisor
    -- items) are JsonItem in PopTracker's Lua API, and JsonItem has no
    -- IconMods property at all - that's LuaItem-only (custom items created
    -- entirely from Lua). Setting .IconMods on a JsonItem is a silent no-op
    -- (confirmed against PopTracker's own Lua API definitions), which is
    -- why an earlier version of this never visibly did anything. JsonItem
    -- DOES have a settable .Icon (an ImageRef), so the overlay has to be
    -- baked into a *new* ImageRef via ImageReference:FromImageReference
    -- and assigned to .Icon instead - same "overlay|path" mod syntax as
    -- JSON's img_mods, just applied at the image-reference level rather
    -- than through a mods string property.
    --
    -- Always bake the overlay from the cached pristine icon (SV_ORIGINAL_
    -- ICON), never from the item's *current* .Icon - onLocation can fire
    -- more than once for the same location (e.g. a resync), and baking
    -- from an already-bordered icon would stack a second overlay on top
    -- of the first instead of being a no-op.
    local sv_index = SUPERVISOR_WIN_MAPPING[location_id]
    if sv_index then
        local sv_obj = Tracker:FindObjectForCode("sv" .. sv_index)
        if sv_obj and sv_obj.Icon then
            if not SV_ORIGINAL_ICON[sv_index] then
                SV_ORIGINAL_ICON[sv_index] = sv_obj.Icon
            end
            sv_obj.Icon = ImageReference:FromImageReference(SV_ORIGINAL_ICON[sv_index], "overlay|images/overlay_gold_border.png")
        end
    end
end

Archipelago:AddClearHandler("nnf clear handler", onClear)
Archipelago:AddItemHandler("nnf item handler", onItem)
Archipelago:AddLocationHandler("nnf location handler", onLocation)
'''
with open(os.path.join(OUT_DIR, "scripts", "autotracking.lua"), "w", encoding="utf-8") as f:
    f.write(autotracking_lua)

init_lua = '''Tracker:AddItems("items/items.json")
Tracker:AddLocations("locations/locations.json")
Tracker:AddLayouts("layouts/layouts.json")
ScriptHost:LoadScript("scripts/autotracking.lua")
'''
with open(os.path.join(OUT_DIR, "scripts", "init.lua"), "w", encoding="utf-8") as f:
    f.write(init_lua)

# ── layouts.json (simple grid + location checklist) ──────────────────────

def item_grid_rows(codes, per_row=10):
    rows = []
    for i in range(0, len(codes), per_row):
        rows.append(codes[i:i + per_row])
    return rows

sv_codes = ["sv0_default_tony"] + [f"sv{i}" for i in range(1, 12)]
shop_codes = [f"item_{d.game_id}" for d in I.ITEM_ITEMS.values()]
perk_codes = [f"perk_{d.perk_id}" for d in I.PERK_ITEMS.values()]
misc_codes = ["tony_skin", "zone_progressive"] + \
             [f"lock_{slug(n).lower()}" for n in I.LOCK_ITEMS] + \
             [f"bonus_{slug(n).lower()}" for n in {**I.FILLER_ITEMS, **I.EXTRA_FILLER_ITEMS}]
round_ms_codes = [f"round_ms_{n}" for n in range(5, 81, 5)]
restock_ms_codes = [f"restock_ms_{n}" for n in L.RESTOCK_THRESHOLDS]
shop_slot_codes = [f"shop_slot_{i}" for i in range(1, len(L.SHOP_LOCATIONS) + 1)]
points_codes = ["points_progress"]

# One tab, divided into labeled groups by category, arranged in two
# horizontal columns so both halves of the window are used (a flat single
# grid at 10-per-row only filled roughly the left half on a wide screen -
# this replaces it with an actual 2-column layout instead of just adding
# more columns to one grid). Left column: Shop Items alone (71, by far
# the biggest category). Right column: Supervisors/Perks/Locks-Traps-
# Bonuses stacked vertically (11+27+15=53) - roughly comparable total
# visual weight to the left column once wrapped into rows, so the two
# columns end up similar heights instead of one towering over the other.
_ITEM_SIZE = "64,64"
_ITEM_MARGIN = "4,4"


def _grid(codes, per_row):
    return {
        "type": "itemgrid",
        "rows": item_grid_rows(codes, per_row),
        "item_size": _ITEM_SIZE,
        "item_margin": _ITEM_MARGIN,
    }


def _group(header, content):
    return {"type": "group", "header": header, "content": content}


layouts = {
    "tracker_default": {
        "type": "layout",
        "key": "main_layout",
    },
    "main_layout": {
        "type": "array",
        "orientation": "horizontal",
        "content": [
            _group("Shop Items", _grid(shop_codes, 8)),
            {
                "type": "array",
                "orientation": "vertical",
                "content": [
                    _group("Supervisors", _grid(sv_codes, 6)),
                    _group("Perks", _grid(perk_codes, 6)),
                    _group("Locks / Zones / Bonuses", _grid(misc_codes, 6)),
                ],
            },
            {
                "type": "array",
                "orientation": "vertical",
                "content": [
                    _group("Round Milestones", _grid(round_ms_codes, 8)),
                    _group("Restock Milestones", _grid(restock_ms_codes, 6)),
                    _group("Shop", _grid(shop_slot_codes, 8)),
                    _group("Points", _grid(points_codes, 1)),
                ],
            },
        ],
    },
}
with open(os.path.join(OUT_DIR, "layouts", "layouts.json"), "w", encoding="utf-8") as f:
    json.dump(layouts, f, indent=2)

print(f"Pack generated at {OUT_DIR}")
print(f"Items: {len(items_json)}, Location groups: {len(locations_json)}, "
      f"Total locations: {sum(len(g['children']) for g in locations_json)}")
print(f"Icons copied: {len(copied_icons)}")
