"""The database layer stores a plan and everything in it, and deleting a plan deletes everything in it."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jump_api.db import init_db, make_engine
from jump_api.models import Activity, Memory, Participant, Place, Plan, RateEvent, Rental


def _engine():
    engine = make_engine("sqlite://")
    init_db(engine)
    return engine


def _seed(s: Session) -> str:
    plan = Plan(title="Big Sur weekend", idea="Big Sur in March, 4 of us", date_start=date(2027, 3, 1),
                date_end=date(2027, 3, 31), nights_min=1, nights_max=2, tz="America/Los_Angeles",
                chat_suggestions={"ana": {"name": "Ana", "interests": {"hiking": 0.8}}})
    ana = Participant(name="Ana", role="organizer", token_hash="a" * 64, interests={"hiking": 1.0}, budget_max=333.33,
                      unavailable=[{"start": "2027-03-06", "end": "2027-03-07"}], car_seats=5)
    plan.participants.append(ana)
    plan.places.append(Place(name="Cliff Cabin", url="https://example.com/cabin", price_per_night=300, fees=60,
                             sleeps=4, bedrooms=2, drive_hours=3.0, distance_miles=150, features=["hot_tub"]))
    plan.activities.append(Activity(name="Waterfall hike", price_per_person=10, interest="hiking", hours=3,
                                    weather_sensitive=True))
    plan.rentals.append(Rental(name="Minivan", seats=7, price_per_day=100, mpg=24))
    s.add(plan)
    s.flush()
    plan.memories.append(Memory(participant_id=ana.id, kind="text", text="best weekend ever"))
    s.add(RateEvent(bucket="create_plan", key="1.2.3.4"))
    s.commit()
    return plan.id


def test_roundtrip_plan_with_children():
    engine = _engine()
    with Session(engine) as s:
        pid = _seed(s)
    with Session(engine) as s:
        plan = s.get(Plan, pid)
        assert len(plan.id) >= 20 and plan.status == "collecting" and plan.created_at is not None
        assert plan.chat_suggestions["ana"]["interests"] == {"hiking": 0.8}
        ana = plan.participants[0]
        assert (ana.name, ana.role, ana.budget_max, ana.car_seats) == ("Ana", "organizer", 333.33, 5)
        assert ana.unavailable == [{"start": "2027-03-06", "end": "2027-03-07"}] and ana.answered_at is None
        assert plan.places[0].features == ["hot_tub"] and plan.places[0].drive_hours == 3.0
        assert plan.activities[0].interest == "hiking" and plan.activities[0].weather_sensitive is True
        assert plan.rentals[0].mpg == 24
        assert plan.memories[0].text == "best weekend ever" and plan.memories[0].participant_id == ana.id
        assert s.scalar(select(func.count()).select_from(RateEvent)) == 1


def test_deleting_plan_deletes_children():
    engine = _engine()
    with Session(engine) as s:
        pid = _seed(s)
    with Session(engine) as s:
        s.delete(s.get(Plan, pid))
        s.commit()
    with Session(engine) as s:
        for model in (Plan, Participant, Place, Activity, Rental, Memory):
            assert s.scalar(select(func.count()).select_from(model)) == 0, model.__name__
