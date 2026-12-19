from jump_nostalgia import core
from jump_nostalgia.engine import analyze
from jump_shared import fixtures as fx


def test_meaning_over_pixels_blurry_laughing_group_photo_wins_cluster():
    a = analyze(fx.completed_trip(), use_vision=False)
    mom = a.moment_by_id
    assert ["med_12", "med_13"] in a.clusters
    assert mom["med_13"].best_of_cluster and not mom["med_12"].best_of_cluster
    assert "laughing" in mom["med_13"].emotions


def test_scores_bounded_and_sorted():
    a = analyze(fx.completed_trip(), use_vision=False)
    scores = [m.score for m in a.moments]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 1.05 for s in scores)


def test_viewer_personalization_boosts_without_hiding():
    base = analyze(fx.completed_trip(), use_vision=False)
    mine = analyze(fx.completed_trip(), viewer="usr_jordan", use_vision=False)
    assert len(mine.moments) == len(base.moments)
    b, m = base.moment_by_id, mine.moment_by_id
    assert m["med_06"].score > b["med_06"].score          # Jordan contributed it
    assert m["med_09"].score == b["med_09"].score          # Leo's landscape untouched
    r = core.run(core.demo_input(viewer_user_id="usr_jordan"))
    assert r.slides[0].title.startswith("Jordan")
    nums = next(s for s in r.slides if s.kind == "numbers")
    assert any("you" in st.label for st in nums.stats)
