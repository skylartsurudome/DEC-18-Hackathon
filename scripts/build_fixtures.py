#!/usr/bin/env python3
"""Build the shared Tahoe demo fixture (shared/fixtures/tahoe/*.json).

SAMPLE DATA ONLY: every person is fictional and every price is illustrative.
Built through the pydantic contracts so the JSON is guaranteed to validate.

    python scripts/build_fixtures.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "shared"))

from jump_shared.contracts import (  # noqa: E402
    AcademicWorkload, ActivitySlot, ApprovedQuote, CalendarEvent, ConsentSettings, Evidence,
    ExpenseBreakdown, ExpenseItem, ExperienceMemory, GroupChatMessage, GroupMember, GroupProfile,
    InspirationItem, Location, MediaContribution, PastExperienceRef, PersonalSchedulingPrefs,
    Preference, Provenance, Reaction, SourceRef, UserProfile,
)

PT = ZoneInfo("America/Los_Angeles")
OUT = ROOT / "shared" / "fixtures" / "tahoe"
EXP = "exp_tahoe_winter_2027"
GRP = "grp_the_group_chat"
BERKELEY = Location(name="Berkeley, CA", region="Bay Area", lat=37.8715, lon=-122.2730)


def t(y, mo, d, h=12, mi=0) -> datetime:
    return datetime(y, mo, d, h, mi, tzinfo=PT)


def dump(name: str, data) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if isinstance(data, list):
        payload = [json.loads(x.model_dump_json()) if hasattr(x, "model_dump_json") else x for x in data]
    elif hasattr(data, "model_dump_json"):
        payload = json.loads(data.model_dump_json())
    else:
        payload = data
    (OUT / f"{name}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------------
# People
# ---------------------------------------------------------------------------
MEMBERS = [
    ("usr_maya", "Maya Chen", "MC", "organizer"),
    ("usr_theo", "Theo Ramirez", "TR", "member"),
    ("usr_priya", "Priya Nair", "PN", "member"),
    ("usr_jordan", "Jordan Okafor", "JO", "member"),
    ("usr_sam", "Sam Patel", "SP", "member"),
    ("usr_leo", "Leo Kim", "LK", "member"),
]


def pref(uid, n, cat, val, sent, strength, kind="explicit", conf=0.8, msg=None):
    ev = [Evidence(source_type="chat_message", source_id=msg)] if msg else []
    return Preference(preference_id=f"pref_{uid[4:]}_{n}", user_id=uid, category=cat, value=val,
                      sentiment=sent, strength=strength, kind=kind, confidence=conf, evidence=ev)


profiles = [
    UserProfile(user_id="usr_maya", display_name="Maya Chen", handle="@mayac", initials="MC",
                home_location=BERKELEY, budget_soft_max_usd=260, budget_hard_max_usd=350,
                dietary=[], consent=ConsentSettings(use_calendar=True, use_media_for_recaps=True),
                preferences=[pref("usr_maya", 1, "activity", "skiing", 0.8, 0.7, msg="msg_004"),
                             pref("usr_maya", 2, "lodging", "unique_cabin", 0.9, 0.8, msg="msg_002"),
                             pref("usr_maya", 3, "activity", "photography", 0.4, 0.3, "inferred", 0.5)]),
    UserProfile(user_id="usr_theo", display_name="Theo Ramirez", handle="@theo.r", initials="TR",
                home_location=BERKELEY, budget_soft_max_usd=280, budget_hard_max_usd=375,
                has_car=True, car_seats=5, willing_to_drive=True,
                consent=ConsentSettings(use_calendar=True, use_media_for_recaps=True),
                preferences=[pref("usr_theo", 1, "activity", "snowboarding", 1.0, 0.95, msg="msg_006"),
                             pref("usr_theo", 2, "activity", "skiing", 0.8, 0.6, "inferred", 0.6),
                             pref("usr_theo", 3, "travel", "early_departure", -0.4, 0.3, "inferred", 0.5, "msg_031")]),
    UserProfile(user_id="usr_priya", display_name="Priya Nair", handle="@priyanair", initials="PN",
                home_location=BERKELEY, budget_soft_max_usd=220, budget_hard_max_usd=260,
                dietary=["vegetarian"],
                consent=ConsentSettings(use_calendar=True, use_media_for_recaps=True),
                preferences=[pref("usr_priya", 1, "vibe", "cozy_cabin", 1.0, 0.9, msg="msg_029"),
                             pref("usr_priya", 2, "activity", "hot_tub", 0.8, 0.6, msg="msg_029"),
                             pref("usr_priya", 3, "activity", "skiing", -0.5, 0.6, msg="msg_029"),
                             pref("usr_priya", 4, "activity", "sledding", 0.7, 0.5, msg="msg_010")]),
    UserProfile(user_id="usr_jordan", display_name="Jordan Okafor", handle="@jordanok", initials="JO",
                home_location=BERKELEY, budget_soft_max_usd=250, budget_hard_max_usd=350,
                consent=ConsentSettings(use_calendar=True, use_academic_data=True, use_media_for_recaps=True),
                preferences=[pref("usr_jordan", 1, "activity", "snowboarding", 0.9, 0.8, msg="msg_007"),
                             pref("usr_jordan", 2, "food", "pizza", 0.6, 0.3, "inferred", 0.5, "msg_012")]),
    UserProfile(user_id="usr_sam", display_name="Sam Patel", handle="@sampatel", initials="SP",
                home_location=BERKELEY, budget_soft_max_usd=200, budget_hard_max_usd=240,
                consent=ConsentSettings(use_calendar=True, use_media_for_recaps=True),
                preferences=[pref("usr_sam", 1, "budget", "low_cost", 1.0, 1.0, msg="msg_027"),
                             pref("usr_sam", 2, "vibe", "cozy_cabin", 0.8, 0.7, msg="msg_034"),
                             pref("usr_sam", 3, "activity", "board_games", 0.7, 0.5, msg="msg_034"),
                             pref("usr_sam", 4, "food", "cook_together", 0.8, 0.5, "inferred", 0.6, "msg_034")]),
    UserProfile(user_id="usr_leo", display_name="Leo Kim", handle="@leokim.jpg", initials="LK",
                home_location=BERKELEY, budget_soft_max_usd=230, budget_hard_max_usd=280,
                consent=ConsentSettings(use_calendar=True, use_media_for_recaps=True),
                preferences=[pref("usr_leo", 1, "activity", "photography", 1.0, 0.9, msg="msg_030"),
                             pref("usr_leo", 2, "destination", "emerald_bay", 0.9, 0.8, msg="msg_015"),
                             pref("usr_leo", 3, "activity", "snowshoeing", 0.6, 0.5, "inferred", 0.6)]),
]

group = GroupProfile(
    group_id=GRP, name="the group chat 🏔️",
    members=[GroupMember(user_id=u, display_name=n, role=r, joined_at=t(2025, 9, 1)) for u, n, _, r in MEMBERS],
    created_at=t(2025, 9, 1),
    history=[
        PastExperienceRef(experience_id="exp_sf_dinner_2026_05", title="Birthday dinner in the Mission", happened=True,
                          on_date=t(2026, 5, 2).date(), who_chose="usr_maya"),
        PastExperienceRef(experience_id="exp_santa_cruz_2026_07", title="Santa Cruz beach day", happened=True,
                          on_date=t(2026, 7, 12).date(), who_chose="usr_theo"),
        PastExperienceRef(experience_id="exp_yosemite_2026", title="Yosemite camping (discussed, never happened)",
                          happened=False),
        PastExperienceRef(experience_id="exp_tahoe_nov_2026", title="Tahoe in November (fizzled)", happened=False),
    ],
)

# ---------------------------------------------------------------------------
# Inspiration
# ---------------------------------------------------------------------------


def R(*pairs):
    return [Reaction(user_id=u, emoji=e) for u, e in pairs]


inspirations = [
    InspirationItem(item_id="insp_01", shared_by="usr_maya", platform="tiktok",
                    url="https://www.tiktok.com/@example/video/0000000001",
                    caption="this glass a-frame in Kings Beach has a hot tub facing the lake 😭 #tahoe #cabin",
                    tags=["cabin", "glass_cabin", "hot_tub", "lake_view", "winter"], location_hint="Kings Beach, Lake Tahoe",
                    shared_at=t(2026, 8, 14, 22, 5), reactions=R(("usr_priya", "😍"), ("usr_sam", "😍"), ("usr_leo", "🔥"))),
    InspirationItem(item_id="insp_02", shared_by="usr_theo", platform="tiktok",
                    url="https://www.tiktok.com/@example/video/0000000002",
                    caption="first chair at Heavenly after a 2ft dump. POV: you called in sick",
                    tags=["snowboarding", "skiing", "powder", "heavenly"], location_hint="Heavenly, South Lake Tahoe",
                    shared_at=t(2026, 9, 3, 19, 40), reactions=R(("usr_jordan", "🔥"), ("usr_maya", "🔥"))),
    InspirationItem(item_id="insp_03", shared_by="usr_leo", platform="instagram",
                    url="https://www.instagram.com/reel/EXAMPLE003/",
                    caption="Emerald Bay sunrise in fresh snow. worth the 5am alarm",
                    tags=["photography", "sunrise", "emerald_bay", "snowshoeing"], location_hint="Emerald Bay State Park",
                    shared_at=t(2026, 10, 2, 8, 15), reactions=R(("usr_maya", "😍"), ("usr_priya", "👀"))),
    InspirationItem(item_id="insp_04", shared_by="usr_priya", platform="tiktok",
                    url="https://www.tiktok.com/@example/video/0000000004",
                    caption="sledding + hot cocoa + cabin board games = perfect winter weekend",
                    tags=["sledding", "cozy_cabin", "board_games", "hot_cocoa"], location_hint="Lake Tahoe",
                    shared_at=t(2026, 10, 20, 21, 30), reactions=R(("usr_sam", "❤️"), ("usr_maya", "❤️"))),
    InspirationItem(item_id="insp_05", shared_by="usr_sam", platform="youtube",
                    url="https://www.youtube.com/watch?v=EXAMPLE0005",
                    caption="Lake Tahoe on a budget: a whole weekend for under $200",
                    transcript="split a cabin, cook dinners, Sierra-at-Tahoe lift tickets are way cheaper than Heavenly, "
                               "sledding is free, carpool and split gas",
                    tags=["budget", "groceries", "carpool", "sierra_at_tahoe"], location_hint="South Lake Tahoe",
                    shared_at=t(2026, 11, 5, 17, 12), reactions=R(("usr_jordan", "👍"), ("usr_priya", "👍"))),
    InspirationItem(item_id="insp_06", shared_by="usr_jordan", platform="web",
                    url="https://example.com/base-camp-pizza-south-lake",
                    caption="Base Camp Pizza in South Lake. the reviews are insane",
                    tags=["pizza", "restaurant", "south_lake"], location_hint="South Lake Tahoe",
                    shared_at=t(2026, 11, 22, 23, 3), reactions=R(("usr_theo", "🍕"))),
    InspirationItem(item_id="insp_07", shared_by="usr_maya", platform="tiktok",
                    url="https://www.tiktok.com/@example/video/0000000007",
                    caption="Yosemite tunnel view in winter is unreal",
                    tags=["yosemite", "hiking", "photography"], location_hint="Yosemite National Park",
                    shared_at=t(2026, 9, 18, 20, 0), reactions=R(("usr_leo", "🔥"))),
]

# ---------------------------------------------------------------------------
# Group chat (Aug 2026 -> trigger on Dec 18 2026 -> follow-ups)
# ---------------------------------------------------------------------------
_chat = [
    ("msg_001", "usr_maya", t(2026, 8, 14, 22, 5), "WE NEED TO GO HERE", ["insp_01"], R(("usr_priya", "😍"), ("usr_sam", "😍"))),
    ("msg_002", "usr_maya", t(2026, 8, 14, 22, 6), "like actually. a glass cabin in the snow?? bro this would be so sick", [], R(("usr_leo", "💯"))),
    ("msg_003", "usr_priya", t(2026, 8, 14, 22, 9), "the hot tub facing the lake... I'm crying", [], []),
    ("msg_004", "usr_maya", t(2026, 9, 3, 19, 41), "ok skiing + that cabin. winter trip. who's in", [], R(("usr_theo", "👍"), ("usr_jordan", "👍"), ("usr_sam", "👍"), ("usr_priya", "👍"))),
    ("msg_005", "usr_theo", t(2026, 9, 3, 19, 40), "this is the energy we need this winter", ["insp_02"], R(("usr_jordan", "🔥"))),
    ("msg_006", "usr_theo", t(2026, 9, 3, 19, 44), "I'm snowboarding every single day no matter what", [], R(("usr_jordan", "😂"))),
    ("msg_007", "usr_jordan", t(2026, 9, 3, 19, 46), "SAME. I haven't boarded since high school I need this", [], []),
    ("msg_008", "usr_maya", t(2026, 9, 18, 20, 0), "or yosemite?? look at this", ["insp_07"], R(("usr_leo", "🔥"))),
    ("msg_009", "usr_leo", t(2026, 9, 18, 20, 4), "yosemite would be insane for photos ngl", [], []),
    ("msg_010", "usr_priya", t(2026, 10, 20, 21, 30), "this is literally all I want from life", ["insp_04"], R(("usr_sam", "❤️"), ("usr_maya", "❤️"))),
    ("msg_011", "usr_maya", t(2026, 10, 21, 12, 3), "tahoe in november?? before it gets crazy", [], R(("usr_theo", "👍"), ("usr_priya", "👍"))),
    ("msg_012", "usr_jordan", t(2026, 10, 21, 12, 30), "november is midterm hell for me but maybe", [], []),
    ("msg_013", "usr_theo", t(2026, 10, 21, 13, 2), "we'll figure it out", [], []),
    ("msg_014", "usr_sam", t(2026, 10, 28, 18, 0), "did we ever decide on november lol", [], R(("usr_maya", "💀"))),
    ("msg_015", "usr_leo", t(2026, 10, 2, 8, 15), "if we go to tahoe I'm doing emerald bay at sunrise. non-negotiable", ["insp_03"], R(("usr_maya", "😍"))),
    ("msg_016", "usr_maya", t(2026, 11, 2, 9, 12), "yosemite for thanksgiving break?", [], R(("usr_leo", "👍"))),
    ("msg_017", "usr_priya", t(2026, 11, 2, 9, 40), "I'm with family for thanksgiving 😭", [], []),
    ("msg_018", "usr_sam", t(2026, 11, 5, 17, 12), "for the record tahoe can be cheap", ["insp_05"], R(("usr_jordan", "👍"), ("usr_priya", "👍"))),
    ("msg_019", "usr_theo", t(2026, 11, 10, 22, 0), "yosemite in spring maybe", [], []),
    ("msg_020", "usr_jordan", t(2026, 11, 22, 23, 3), "if we do tahoe we're eating here", ["insp_06"], R(("usr_theo", "🍕"))),
    ("msg_021", "usr_leo", t(2026, 11, 30, 19, 0), "we've said yosemite like 5 times now", [], R(("usr_maya", "😂"), ("usr_sam", "😂"))),
    ("msg_022", "usr_maya", t(2026, 12, 5, 16, 20), "ok after finals we HAVE to plan something", [], R(("usr_theo", "👍"), ("usr_priya", "👍"), ("usr_sam", "👍"), ("usr_jordan", "👍"), ("usr_leo", "👍"))),
    ("msg_023", "usr_theo", t(2026, 12, 12, 1, 15), "someone remind me after finals", [], []),
    ("msg_024", "usr_sam", t(2026, 12, 14, 10, 0), "yosemite tho", [], R(("usr_leo", "😂"))),
    # --- trigger ---
    ("msg_025", "usr_theo", t(2026, 12, 18, 13, 2), "Bro are we ever actually going to Tahoe?", [], R(("usr_maya", "😭"), ("usr_jordan", "💀"))),
    ("msg_026", "usr_maya", t(2026, 12, 18, 13, 4), "we actually need to go to Tahoe before break ends fr. let's actually make this happen", [], R(("usr_priya", "❤️"), ("usr_leo", "❤️"))),
    ("msg_027", "usr_sam", t(2026, 12, 18, 13, 6), "I'm down if it's not expensive. like ideally under 200 all in, 240 is my absolute max", [], []),
    ("msg_028", "usr_theo", t(2026, 12, 18, 13, 7), "I can drive. outback fits 5", [], R(("usr_maya", "🙏"))),
    ("msg_029", "usr_priya", t(2026, 12, 18, 13, 10), "lowkey I'd rather do a cozy cabin + hot tub than ski all day. I'm not a good skier lol", [], R(("usr_sam", "💯"))),
    ("msg_030", "usr_leo", t(2026, 12, 18, 13, 12), "I'm bringing the camera. emerald bay at sunrise, I said what I said", [], []),
    ("msg_031", "usr_theo", t(2026, 12, 18, 13, 13), "sunrise?? who is waking up for sunrise 😂", [], R(("usr_jordan", "😂"), ("usr_sam", "😂"))),
    ("msg_032", "usr_jordan", t(2026, 12, 18, 13, 20), "I'm in but my chem 1A midterm is the 19th so I can't be gone the whole long weekend", [], []),
    ("msg_033", "usr_leo", t(2026, 12, 18, 13, 22), "I work fridays till 2 btw", [], []),
    ("msg_034", "usr_sam", t(2026, 12, 18, 13, 25), "cabin + board games + we cook = cheap and elite", [], R(("usr_priya", "❤️"), ("usr_maya", "👍"))),
    ("msg_035", "usr_maya", t(2026, 12, 18, 13, 27), "the glass cabin from august is still the dream 👀", [], R(("usr_priya", "😍"))),
]
chat = [GroupChatMessage(message_id=i, group_id=GRP, sender_id=s, sent_at=ts, text=txt, inspiration_ids=insp, reactions=rx)
        for i, s, ts, txt, insp, rx in _chat]
chat.sort(key=lambda m: m.sent_at)

# ---------------------------------------------------------------------------
# Calendars, workloads, scheduling prefs (search range Jan 8 - Jan 24, 2027)
# ---------------------------------------------------------------------------
cal: list[CalendarEvent] = []
_n = 0


def ev(uid, title, start, end, kind="other", flexible=False):
    global _n
    _n += 1
    cal.append(CalendarEvent(event_id=f"cal_{_n:03d}", user_id=uid, title=title, start=start, end=end,
                             kind=kind, flexible=flexible, source="fixture"))


# Spring classes (fictional) start Mon Jan 11 2027. Jan 18 is MLK Day (no class).
for d in (11, 13, 15, 20, 22):
    ev("usr_jordan", "CHEM 1A lecture", t(2027, 1, d, 10), t(2027, 1, d, 11), "class")
for d in (12, 14, 19, 21):
    ev("usr_jordan", "DATA C8 lecture", t(2027, 1, d, 9, 30), t(2027, 1, d, 11), "class")
ev("usr_jordan", "CHEM 1A Midterm 1", t(2027, 1, 19, 12), t(2027, 1, 19, 13, 30), "class")
for d in (8, 15, 22):
    ev("usr_leo", "Shift @ campus bookstore", t(2027, 1, d, 8), t(2027, 1, d, 14), "work")
for d in (9, 23):
    ev("usr_sam", "Café shift", t(2027, 1, d, 7), t(2027, 1, d, 15), "work")
ev("usr_sam", "Café shift", t(2027, 1, 24, 7), t(2027, 1, 24, 13), "work")
for d in (11, 13, 15):
    ev("usr_priya", "BIO 1B lab", t(2027, 1, d, 13), t(2027, 1, d, 15, 30), "class")
ev("usr_priya", "BIO 1B lab", t(2027, 1, 22, 13), t(2027, 1, 22, 15, 30), "class")
ev("usr_maya", "Sister's birthday dinner", t(2027, 1, 23, 18), t(2027, 1, 23, 22), "social")
ev("usr_maya", "Gym", t(2027, 1, 16, 9), t(2027, 1, 16, 10), "exercise", flexible=True)
ev("usr_theo", "Dentist appointment", t(2027, 1, 12, 15), t(2027, 1, 12, 16), "appointment")
ev("usr_theo", "Intramural basketball", t(2027, 1, 10, 18), t(2027, 1, 10, 20), "exercise", flexible=True)

workloads = [
    AcademicWorkload(workload_id="wl_jordan_chem_mt1", user_id="usr_jordan", course="CHEM 1A", title="Midterm 1 study",
                     kind="exam", due_at=t(2027, 1, 19, 12), estimated_hours=6.0, estimate_source="heuristic",
                     confidence=0.6, confirmed=False),
    AcademicWorkload(workload_id="wl_jordan_data8_hw02", user_id="usr_jordan", course="DATA C8", title="Homework 02",
                     kind="assignment", due_at=t(2027, 1, 18, 23, 59), estimated_hours=3.0, estimate_source="history",
                     confidence=0.7, remaining_fraction=0.9, confirmed=False),
    AcademicWorkload(workload_id="wl_jordan_data8_lab02", user_id="usr_jordan", course="DATA C8", title="Lab 02",
                     kind="assignment", due_at=t(2027, 1, 18, 23, 59), estimated_hours=1.5, estimate_source="history",
                     confidence=0.7, confirmed=False),
    AcademicWorkload(workload_id="wl_jordan_ugba_proj", user_id="usr_jordan", course="UGBA 88", title="Analytics project milestone",
                     kind="project", due_at=t(2027, 1, 22, 17), estimated_hours=4.0, estimate_source="user",
                     confidence=0.8, confirmed=True),
    AcademicWorkload(workload_id="wl_priya_bio_essay", user_id="usr_priya", course="BIO 1B", title="Lab report 1",
                     kind="assignment", due_at=t(2027, 1, 20, 23, 59), estimated_hours=3.0, estimate_source="heuristic",
                     confidence=0.5, confirmed=False),
]

prefs = [
    PersonalSchedulingPrefs(user_id="usr_maya", sleep_start="00:30", sleep_end="08:30"),
    PersonalSchedulingPrefs(user_id="usr_theo", sleep_start="01:30", sleep_end="09:30", earliest_social_start="10:00"),
    PersonalSchedulingPrefs(user_id="usr_priya", sleep_start="23:30", sleep_end="07:30"),
    PersonalSchedulingPrefs(user_id="usr_jordan", sleep_start="01:00", sleep_end="09:00", protect_day_before_exam=True,
                            study_blocks=["sun 19:00-23:00"]),
    PersonalSchedulingPrefs(user_id="usr_sam", sleep_start="23:00", sleep_end="06:30"),
    PersonalSchedulingPrefs(user_id="usr_leo", sleep_start="00:00", sleep_end="05:30", extra_travel_buffer_minutes=15),
]

# ---------------------------------------------------------------------------
# Atlas catalog (illustrative prices, mock weather)
# ---------------------------------------------------------------------------
catalog = {
    "_notice": "SAMPLE DATA. Prices, listings and weather are illustrative, not live quotes.",
    "origin": json.loads(BERKELEY.model_dump_json()),
    "destination": "Lake Tahoe",
    "accommodations": [
        {"listing_id": "acc_pinecrest_3br", "name": "Pinecrest 3BR Cabin", "area": "south", "location": "South Lake Tahoe, CA",
         "lat": 38.9332, "lon": -119.9844, "capacity": 8, "bedrooms": 3, "price_per_night": 249, "fees": 120,
         "drive_minutes_from_origin": 210, "features": ["hot_tub", "fireplace", "full_kitchen", "near_heavenly"],
         "memorability": 0.55, "image": "/media/catalog/pinecrest.jpg"},
        {"listing_id": "acc_glasshouse_aframe", "name": "Glasshouse A-Frame", "area": "north", "location": "Kings Beach, CA",
         "lat": 39.2377, "lon": -120.0266, "capacity": 6, "bedrooms": 2, "price_per_night": 395, "fees": 170,
         "drive_minutes_from_origin": 200, "features": ["glass_wall", "lake_view", "hot_tub", "fireplace", "full_kitchen"],
         "memorability": 0.95, "inspiration_ids": ["insp_01"], "image": "/media/catalog/glasshouse.jpg"},
        {"listing_id": "acc_lakeview_condo", "name": "Tahoe City Lakeview Condo", "area": "north", "location": "Tahoe City, CA",
         "lat": 39.1677, "lon": -120.1452, "capacity": 6, "bedrooms": 3, "price_per_night": 335, "fees": 160,
         "drive_minutes_from_origin": 195, "features": ["lake_view", "full_kitchen", "near_palisades"],
         "memorability": 0.6, "image": "/media/catalog/lakeview.jpg"},
        {"listing_id": "acc_donner_condo", "name": "Donner Lake Condo", "area": "north", "location": "Truckee, CA",
         "lat": 39.3239, "lon": -120.2346, "capacity": 6, "bedrooms": 2, "price_per_night": 210, "fees": 120,
         "drive_minutes_from_origin": 185, "features": ["full_kitchen", "near_northstar"],
         "memorability": 0.4, "image": "/media/catalog/donner.jpg"},
        {"listing_id": "acc_meyers_cabin", "name": "Meyers Budget Cabin", "area": "south", "location": "Meyers, CA",
         "lat": 38.8563, "lon": -120.0124, "capacity": 6, "bedrooms": 2, "price_per_night": 189, "fees": 95,
         "drive_minutes_from_origin": 200, "features": ["fireplace", "full_kitchen", "near_sierra_at_tahoe"],
         "memorability": 0.45, "image": "/media/catalog/meyers.jpg"},
        {"listing_id": "acc_zephyr_lakefront", "name": "Zephyr Cove Lakefront Cabin", "area": "south", "location": "Zephyr Cove, NV",
         "lat": 39.0063, "lon": -119.9474, "capacity": 8, "bedrooms": 4, "price_per_night": 610, "fees": 250,
         "drive_minutes_from_origin": 215, "features": ["lakefront", "sauna", "hot_tub", "private_dock", "full_kitchen"],
         "memorability": 0.9, "image": "/media/catalog/zephyr.jpg"},
        {"listing_id": "acc_hostel_bunks", "name": "South Lake Hostel (private 6-bunk room)", "area": "south",
         "location": "South Lake Tahoe, CA", "lat": 38.9446, "lon": -119.9686, "capacity": 6, "bedrooms": 1,
         "price_per_night": 168, "fees": 0, "drive_minutes_from_origin": 210,
         "features": ["shared_kitchen", "shared_bath"], "memorability": 0.3, "image": "/media/catalog/hostel.jpg"},
        {"listing_id": "acc_incline_chalet", "name": "Incline Village Chalet", "area": "north", "location": "Incline Village, NV",
         "lat": 39.2513, "lon": -119.9724, "capacity": 7, "bedrooms": 3, "price_per_night": 398, "fees": 180,
         "drive_minutes_from_origin": 205, "features": ["hot_tub", "fireplace", "lake_view", "full_kitchen"],
         "memorability": 0.75, "image": "/media/catalog/incline.jpg"},
    ],
    "resorts": [
        {"id": "heavenly", "name": "Heavenly", "area": "south", "lift_ticket": 159, "rental": 50, "memorability": 0.8},
        {"id": "palisades", "name": "Palisades Tahoe", "area": "north", "lift_ticket": 179, "rental": 55, "memorability": 0.85},
        {"id": "northstar", "name": "Northstar", "area": "north", "lift_ticket": 169, "rental": 55, "memorability": 0.7},
        {"id": "sierra", "name": "Sierra-at-Tahoe", "area": "south", "lift_ticket": 89, "rental": 45, "memorability": 0.55},
        {"id": "kirkwood", "name": "Kirkwood", "area": "south", "lift_ticket": 109, "rental": 45, "memorability": 0.65},
        {"id": "homewood", "name": "Homewood", "area": "north", "lift_ticket": 79, "rental": 45, "memorability": 0.6},
    ],
    "activities": [
        {"id": "act_ski_day", "name": "Ski / snowboard day", "category": "skiing", "uses_resort": True, "hours": 6,
         "cost_per_person": 0, "weather_sensitive": True, "tags": ["skiing", "snowboarding"]},
        {"id": "act_emerald_sunrise", "name": "Emerald Bay sunrise photo walk", "category": "photography", "area": "south",
         "hours": 2.5, "cost_per_person": 10, "weather_sensitive": True, "starts": "06:15",
         "tags": ["photography", "sunrise", "emerald_bay", "snowshoeing"], "memorability": 0.9},
        {"id": "act_snowshoe", "name": "Snowshoe trail + rentals", "category": "snowshoeing", "hours": 3,
         "cost_per_person": 25, "weather_sensitive": True, "tags": ["snowshoeing", "photography"], "memorability": 0.6},
        {"id": "act_sledding", "name": "Sledding hill (bring sleds)", "category": "sledding", "hours": 2,
         "cost_per_person": 5, "weather_sensitive": False, "tags": ["sledding"], "memorability": 0.6},
        {"id": "act_gondola", "name": "Heavenly scenic gondola", "category": "sightseeing", "area": "south", "hours": 2,
         "cost_per_person": 79, "weather_sensitive": True, "tags": ["photography", "views"], "memorability": 0.7},
        {"id": "act_ice_skating", "name": "Ice skating at the village", "category": "skating", "hours": 1.5,
         "cost_per_person": 25, "weather_sensitive": False, "tags": ["skating"], "memorability": 0.5},
        {"id": "act_sand_harbor_sunset", "name": "Sand Harbor sunset", "category": "photography", "area": "north",
         "hours": 1.5, "cost_per_person": 10, "weather_sensitive": True, "tags": ["photography", "sunset"], "memorability": 0.8},
        {"id": "act_snowmobile", "name": "Guided snowmobile tour", "category": "adventure", "hours": 2,
         "cost_per_person": 189, "weather_sensitive": True, "tags": ["adventure"], "memorability": 0.95},
        {"id": "act_cabin_night", "name": "Cabin night: hot tub, cooking, board games", "category": "cozy", "hours": 4,
         "cost_per_person": 0, "weather_sensitive": False, "tags": ["cozy_cabin", "board_games", "hot_tub", "cook_together"],
         "memorability": 0.65},
        {"id": "act_stargazing", "name": "Stargazing at the lake", "category": "outdoors", "hours": 1,
         "cost_per_person": 0, "weather_sensitive": True, "tags": ["photography", "outdoors"], "memorability": 0.6},
    ],
    "restaurants": [
        {"id": "rest_base_camp", "name": "Base Camp Pizza", "area": "south", "cost_per_person": 22, "vegetarian": True,
         "inspiration_ids": ["insp_06"]},
        {"id": "rest_sprouts", "name": "Sprouts Cafe", "area": "south", "cost_per_person": 18, "vegetarian": True},
        {"id": "rest_fire_sign", "name": "Fire Sign Cafe", "area": "north", "cost_per_person": 24, "vegetarian": True},
        {"id": "rest_gar_woods", "name": "Gar Woods Grill & Pier (lakeside)", "area": "north", "cost_per_person": 55,
         "vegetarian": True, "memorability": 0.85},
    ],
    "groceries_per_person_per_day": 14,
    "lift_ticket_note": "advance-purchase single-day prices, illustrative",
    "transport": {
        "owned_vehicles": [{"owner": "usr_theo", "name": "Theo's Outback", "seats": 5, "mpg": 28}],
        "rentals": [
            {"id": "rent_suv7", "name": "7-seat SUV rental", "seats": 7, "price_per_day": 142, "mpg": 22},
            {"id": "rent_minivan", "name": "Minivan rental", "seats": 7, "price_per_day": 129, "mpg": 24},
            {"id": "rent_compact", "name": "Compact AWD rental", "seats": 5, "price_per_day": 89, "mpg": 30},
        ],
        "transit": [{"id": "transit_amtrak_truckee", "name": "Capitol Corridor + bus to Truckee", "price_per_person_round_trip": 68,
                     "minutes_each_way": 300, "area": "north"}],
        "gas_price_per_gallon": 4.89,
        "one_way_miles": {"south": 190, "north": 185},
        "chain_control_risk_days": ["2027-01-16"],
        "parking_per_day": {"heavenly": 0, "palisades": 30, "northstar": 25, "sierra": 0, "kirkwood": 0, "homewood": 0},
    },
    "weather": [
        {"date": "2027-01-15", "summary": "Clear, cold evening", "high_f": 38, "low_f": 18, "snow_in": 0},
        {"date": "2027-01-16", "summary": "Snow storm through mid-day", "high_f": 30, "low_f": 20, "snow_in": 9},
        {"date": "2027-01-17", "summary": "Bluebird powder day", "high_f": 35, "low_f": 15, "snow_in": 0},
        {"date": "2027-01-18", "summary": "Sunny", "high_f": 40, "low_f": 19, "snow_in": 0},
        {"date": "2027-01-22", "summary": "Partly cloudy", "high_f": 41, "low_f": 22, "snow_in": 0},
        {"date": "2027-01-23", "summary": "Light snow", "high_f": 33, "low_f": 21, "snow_in": 3},
        {"date": "2027-01-24", "summary": "Sunny", "high_f": 39, "low_f": 17, "snow_in": 0},
        {"date": "2027-01-08", "summary": "Sunny", "high_f": 42, "low_f": 20, "snow_in": 0},
        {"date": "2027-01-09", "summary": "Sunny", "high_f": 44, "low_f": 21, "snow_in": 0},
        {"date": "2027-01-10", "summary": "Cloudy", "high_f": 40, "low_f": 23, "snow_in": 0},
    ],
    "weather_source": "mock (sample fixture)",
}

# ---------------------------------------------------------------------------
# Completed trip (for Nostalgia) - an explicitly labeled SAMPLE of what the
# Tahoe trip could look like after it happens. Replace media with real,
# voluntarily contributed photos for the demo.
# ---------------------------------------------------------------------------
loc_cabin = Location(name="Pinecrest 3BR Cabin, South Lake Tahoe", region="Lake Tahoe", lat=38.9332, lon=-119.9844)
planned = [
    ActivitySlot(activity_id="plan_1", name="Drive up (two cars)", category="travel", start=t(2027, 1, 15, 16), end=t(2027, 1, 15, 19, 45)),
    ActivitySlot(activity_id="plan_2", name="Emerald Bay sunrise photo walk", category="photography", start=t(2027, 1, 16, 6, 15), end=t(2027, 1, 16, 8, 45), weather_sensitive=True),
    ActivitySlot(activity_id="plan_3", name="Ski / snowboard day at Heavenly", category="skiing", start=t(2027, 1, 16, 9, 30), end=t(2027, 1, 16, 15, 30), weather_sensitive=True),
    ActivitySlot(activity_id="plan_4", name="Cabin night: hot tub, cooking, board games", category="cozy", start=t(2027, 1, 16, 18), end=t(2027, 1, 16, 23)),
    ActivitySlot(activity_id="plan_5", name="Sledding + brunch", category="sledding", start=t(2027, 1, 17, 9), end=t(2027, 1, 17, 12)),
    ActivitySlot(activity_id="plan_6", name="Drive home", category="travel", start=t(2027, 1, 17, 15), end=t(2027, 1, 17, 18, 45)),
]
actual = [
    ActivitySlot(activity_id="act_1", name="Drive up (took 5 hours, chain control)", category="travel", start=t(2027, 1, 15, 16), end=t(2027, 1, 15, 21, 5)),
    ActivitySlot(activity_id="act_2", name="Emerald Bay sunrise (everyone overslept)", category="photography", start=t(2027, 1, 16, 6, 15), end=t(2027, 1, 16, 6, 15)),
    ActivitySlot(activity_id="act_3", name="Storm day: sledding behind the cabin", category="sledding", start=t(2027, 1, 16, 11), end=t(2027, 1, 16, 14)),
    ActivitySlot(activity_id="act_4", name="Sam's chili + 4-hour board game marathon", category="cozy", start=t(2027, 1, 16, 17), end=t(2027, 1, 16, 23, 30)),
    ActivitySlot(activity_id="act_5", name="Bluebird powder morning at Heavenly (Theo, Jordan, Maya)", category="skiing", start=t(2027, 1, 17, 8, 30), end=t(2027, 1, 17, 13), participants=["usr_theo", "usr_jordan", "usr_maya"]),
    ActivitySlot(activity_id="act_6", name="Snowshoe to the Emerald Bay overlook (Leo, Priya, Sam)", category="snowshoeing", start=t(2027, 1, 17, 9), end=t(2027, 1, 17, 12), participants=["usr_leo", "usr_priya", "usr_sam"]),
    ActivitySlot(activity_id="act_7", name="Drive home", category="travel", start=t(2027, 1, 17, 14, 45), end=t(2027, 1, 17, 18, 30)),
]
trip_chat_raw = [
    ("tmsg_01", "usr_theo", t(2027, 1, 15, 17, 30), "ETA 3 hours trust", R(("usr_maya", "🤞"))),
    ("tmsg_02", "usr_maya", t(2027, 1, 15, 20, 10), "it has been 4 hours theo", R(("usr_sam", "💀"), ("usr_jordan", "💀"), ("usr_priya", "💀"), ("usr_leo", "💀"))),
    ("tmsg_03", "usr_jordan", t(2027, 1, 15, 21, 6), "WE MADE IT OUT OF THE GROUP CHAT", R(("usr_maya", "🎉"), ("usr_theo", "🎉"), ("usr_priya", "🎉"), ("usr_sam", "🎉"), ("usr_leo", "🎉"))),
    ("tmsg_04", "usr_leo", t(2027, 1, 16, 5, 40), "alarm 1. who's up", []),
    ("tmsg_05", "usr_leo", t(2027, 1, 16, 9, 2), "6 alarms. zero survivors. including me", R(("usr_maya", "😂"), ("usr_theo", "😂"), ("usr_priya", "😂"), ("usr_sam", "😂"), ("usr_jordan", "😂"))),
    ("tmsg_06", "usr_priya", t(2027, 1, 16, 12, 15), "storm day = sled day. best plan change ever", R(("usr_sam", "❤️"))),
    ("tmsg_07", "usr_sam", t(2027, 1, 16, 19, 30), "chili is served. michelin who?", R(("usr_maya", "🔥"), ("usr_theo", "🔥"), ("usr_priya", "🔥"), ("usr_jordan", "🔥"), ("usr_leo", "🔥"))),
    ("tmsg_08", "usr_theo", t(2027, 1, 16, 23, 10), "catan has ended friendships tonight", R(("usr_jordan", "😂"), ("usr_sam", "😂"), ("usr_priya", "😂"))),
    ("tmsg_09", "usr_jordan", t(2027, 1, 17, 10, 0), "first chair on a powder day. I understand the tiktok now", R(("usr_theo", "🔥"))),
    ("tmsg_10", "usr_leo", t(2027, 1, 17, 11, 20), "got the emerald bay shot. at 11am. it counts", R(("usr_maya", "😍"), ("usr_priya", "😍"))),
    ("tmsg_11", "usr_maya", t(2027, 1, 17, 19, 0), "best weekend of the year. where are we going next", R(("usr_theo", "❤️"), ("usr_priya", "❤️"), ("usr_sam", "❤️"), ("usr_jordan", "❤️"), ("usr_leo", "❤️"))),
]
trip_chat = [GroupChatMessage(message_id=i, group_id=GRP, sender_id=s, sent_at=ts, text=txt, reactions=rx)
             for i, s, ts, txt, rx in trip_chat_raw]

_media_spec = [
    ("med_01", "usr_maya", "photo", t(2027, 1, 15, 21, 10), "We made it (5 hours later)", ["usr_maya", "usr_theo", "usr_priya", "usr_jordan", "usr_sam", "usr_leo"], 5, True),
    ("med_02", "usr_theo", "photo", t(2027, 1, 15, 18, 40), "chain control at Echo Summit", ["usr_theo"], 2, False),
    ("med_03", "usr_leo", "photo", t(2027, 1, 16, 9, 5), "the 6 alarms", [], 4, False),
    ("med_04", "usr_priya", "video", t(2027, 1, 16, 12, 20), "Sam vs the sled hill (sled won)", ["usr_sam"], 5, True),
    ("med_05", "usr_sam", "photo", t(2027, 1, 16, 19, 31), "chili night", ["usr_sam", "usr_priya"], 5, False),
    ("med_06", "usr_jordan", "photo", t(2027, 1, 16, 23, 0), "Catan war room", ["usr_theo", "usr_jordan", "usr_maya"], 3, False),
    ("med_07", "usr_priya", "photo", t(2027, 1, 16, 21, 40), "hot tub in the snow", ["usr_priya", "usr_maya", "usr_sam"], 4, True),
    ("med_08", "usr_theo", "video", t(2027, 1, 17, 9, 45), "first chair powder run", ["usr_theo", "usr_jordan"], 3, False),
    ("med_09", "usr_leo", "photo", t(2027, 1, 17, 11, 20), "Emerald Bay. 11am sunrise.", [], 5, True),
    ("med_10", "usr_leo", "photo", t(2027, 1, 17, 11, 25), "snowshoe crew", ["usr_leo", "usr_priya", "usr_sam"], 3, False),
    ("med_11", "usr_maya", "photo", t(2027, 1, 17, 12, 50), "goggle tan", ["usr_maya"], 2, False),
    ("med_12", "usr_jordan", "photo", t(2027, 1, 17, 14, 30), "group photo before the drive home", ["usr_maya", "usr_theo", "usr_priya", "usr_jordan", "usr_sam", "usr_leo"], 5, True),
    ("med_13", "usr_leo", "photo", t(2027, 1, 17, 14, 32), "group photo (blurry, everyone laughing)", ["usr_maya", "usr_theo", "usr_priya", "usr_jordan", "usr_sam", "usr_leo"], 5, True),
    ("med_14", "usr_sam", "photo", t(2027, 1, 16, 14, 0), "the snow fort", ["usr_jordan", "usr_sam"], 2, False),
]
media = [
    MediaContribution(media_id=mid, experience_id=EXP, contributed_by=by, kind=kind,
                      uri=f"/fixtures/tahoe/media/{mid}.svg", captured_at=ts, caption=cap, tagged_user_ids=tags,
                      reactions=[Reaction(user_id=u, emoji="❤️") for u, *_ in MEMBERS[:n]],
                      is_favorite=fav, approved_for_recap=True, is_demo_placeholder=True,
                      duration_s=12.0 if kind == "video" else None, location=loc_cabin)
    for mid, by, kind, ts, cap, tags, n, fav in _media_spec
]
quotes = [
    ApprovedQuote(quote_id="q_01", speaker_id="usr_theo", text="ETA 3 hours trust", said_at=t(2027, 1, 15, 17, 30),
                  context="The drive took 5 hours.", source_message_id="tmsg_01"),
    ApprovedQuote(quote_id="q_02", speaker_id="usr_leo", text="6 alarms. zero survivors. including me",
                  said_at=t(2027, 1, 16, 9, 2), source_message_id="tmsg_05"),
    ApprovedQuote(quote_id="q_03", speaker_id="usr_sam", text="chili is served. michelin who?", said_at=t(2027, 1, 16, 19, 30),
                  source_message_id="tmsg_07"),
    ApprovedQuote(quote_id="q_04", speaker_id="usr_theo", text="catan has ended friendships tonight", said_at=t(2027, 1, 16, 23, 10),
                  source_message_id="tmsg_08"),
]


def item(cat, label, total, members, src="sample receipt"):
    return ExpenseItem(category=cat, label=label, total=total, split_among=members,
                       per_person=round(total / len(members), 2), estimated=False, source=src)


everyone = [u for u, *_ in MEMBERS]
items = [
    item("lodging", "Pinecrest 3BR Cabin, 2 nights + fees", 723.0, everyone),
    item("fuel", "Gas, two cars round trip", 112.4, everyone),
    item("transport", "Compact AWD rental, 3 days", 267.0, everyone),
    item("food", "Groceries (chili night + breakfasts)", 138.6, everyone),
    item("food", "Base Camp Pizza", 131.0, everyone),
    item("tickets", "Heavenly lift tickets x3", 567.0, ["usr_theo", "usr_jordan", "usr_maya"]),
    item("rentals", "Snowshoe rentals x3", 75.0, ["usr_leo", "usr_priya", "usr_sam"]),
]
per_member = {u: round(sum(i.per_person for i in items if u in i.split_among), 2) for u in everyone}
expenses = ExpenseBreakdown(items=items, total=round(sum(i.total for i in items), 2),
                            per_person=round(sum(per_member.values()) / len(everyone), 2), per_member=per_member)

completed = ExperienceMemory(
    experience_id=EXP, group_id=GRP, title="Tahoe, finally.", destination=loc_cabin,
    start=t(2027, 1, 15, 16), end=t(2027, 1, 17, 18, 30),
    participants=group.members,
    origin_message=next(m for m in chat if m.message_id == "msg_025"),
    planning_started_at=t(2026, 8, 14, 22, 5), confirmed_at=t(2026, 12, 18, 14, 2),
    planned_itinerary=planned, actual_itinerary=actual, chat_messages=trip_chat, media=media, quotes=quotes,
    expenses=expenses, miles_traveled=380.0,
    user_memories=["Priya taught everyone a card game nobody understood", "Jordan studied chem in the car on the way home"],
    provenance=Provenance(mode="mock", generated_by="fixture-builder",
                          sources=[SourceRef(name="tahoe sample fixture", kind="fixture", is_mock=True)],
                          notes=["SAMPLE completed trip for the Nostalgia demo. Media are placeholders: replace with real, "
                                 "voluntarily contributed photos before demo day."]),
)

# ---------------------------------------------------------------------------
# Placeholder media (SVG cards so the recap renders before real photos exist)
# ---------------------------------------------------------------------------
PALETTES = ["#FF5A36", "#7C3AED", "#0EA5E9", "#10B981", "#F59E0B", "#EC4899", "#14B8A6"]


def placeholder_svg(mid: str, caption: str, idx: int) -> str:
    a, b = PALETTES[idx % len(PALETTES)], PALETTES[(idx + 3) % len(PALETTES)]
    safe = caption.replace("&", "&amp;").replace("<", "&lt;")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>
  <rect width="1080" height="1350" fill="url(#g)"/>
  <text x="60" y="1200" font-family="Helvetica, Arial, sans-serif" font-size="56" font-weight="700" fill="#fff">{safe}</text>
  <text x="60" y="1270" font-family="Helvetica, Arial, sans-serif" font-size="30" fill="#ffffffcc">SAMPLE PLACEHOLDER · {mid}</text>
</svg>
"""


def main() -> None:
    dump("group", group)
    dump("profiles", profiles)
    dump("inspirations", inspirations)
    dump("chat", chat)
    dump("calendars", cal)
    dump("workloads", workloads)
    dump("scheduling_prefs", prefs)
    dump("catalog", catalog)
    dump("completed_trip", completed)
    media_dir = OUT / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    for i, (mid, _, _, _, cap, *_rest) in enumerate(_media_spec):
        (media_dir / f"{mid}.svg").write_text(placeholder_svg(mid, cap, i))
    print(f"wrote fixtures to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
