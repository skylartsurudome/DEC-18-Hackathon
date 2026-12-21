"""After the trip: photos and favorite messages, private to the plan, become the recap story."""

import io
import time
from urllib.parse import parse_qs, urlsplit

from PIL import Image

from plans_helpers import auth
from test_event import _choose, _planned, _rsvp

MiB = 1024 * 1024


def photo(color=(200, 100, 50), gps=True, fmt="JPEG", size=(96, 64)) -> bytes:
    img = Image.new("RGB", size, color)
    exif = Image.Exif()
    exif[0x0132] = "2027:03:13 10:15:00"                       # DateTime
    if gps:
        exif[0x8825] = {1: "N", 2: (37.0, 46.0, 30.0), 3: "W", 4: (122.0, 25.0, 10.0)}   # GPSInfo
    buf = io.BytesIO()
    img.save(buf, fmt, exif=exif)
    return buf.getvalue()


def _upload(client, s, name, data, filename="trip.jpg", content_type="image/jpeg"):
    return client.post(f"/v1/plans/{s['plan_id']}/memories", headers=auth(s["tokens"][name]),
                       files={"file": (filename, data, content_type)})


def _note(client, s, name, text):
    return client.post(f"/v1/plans/{s['plan_id']}/memories", headers=auth(s["tokens"][name]), data={"text": text})


def _event(client):
    s = _planned(client)
    _choose(client, s)
    for n in ("Ana", "Ben", "Cy"):
        _rsvp(client, s, n, "in")
    return s


def _get_media(client, url):
    return client.get(url.removeprefix("/api"))


def test_photo_upload_strips_gps(client):
    s = _event(client)
    original = photo()
    assert Image.open(io.BytesIO(original)).getexif().get_ifd(0x8825)   # the fixture really has GPS
    r = _upload(client, s, "Ana", original)
    assert r.status_code == 201 and r.json()["kind"] == "photo"
    items = client.get(f"/v1/plans/{s['plan_id']}/memories", headers=auth(s["tokens"]["Ben"])).json()
    assert items[0]["by"] == "Ana" and items[0]["mine"] is False
    stored = _get_media(client, items[0]["url"])
    assert stored.status_code == 200 and stored.headers["content-type"] == "image/jpeg"
    exif = Image.open(io.BytesIO(stored.content)).getexif()
    assert not exif.get_ifd(0x8825) and exif.get(0x0132) == "2027:03:13 10:15:00"


def _png_header(width: int, height: int) -> bytes:
    """A tiny file that claims to be a huge PNG (it would take gigabytes to decode)."""
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b"")


def test_huge_photos_are_refused_before_decoding(monkeypatch):
    import pytest
    from PIL import Image as PILImage

    from jump_api.media import MediaError, clean_photo
    loads = []
    monkeypatch.setattr(PILImage.Image, "load", lambda self, *a: loads.append(self.size))
    for w, h in ((10_000, 8_000), (16_000, 16_000)):   # 80 and 256 megapixels
        with pytest.raises(MediaError) as err:
            clean_photo(_png_header(w, h))
        assert "too large" in str(err.value) and err.value.status == 422
    assert loads == [], "nothing was decoded"


def test_rejects_non_images(client):
    s = _event(client)
    assert _upload(client, s, "Ana", b"just some text, not a photo").status_code == 422
    gif = io.BytesIO()
    Image.new("RGB", (8, 8)).save(gif, "GIF")
    assert _upload(client, s, "Ana", gif.getvalue(), "a.gif", "image/gif").status_code == 422
    assert _upload(client, s, "Ana", b"\xff" * (11 * MiB)).status_code == 413
    assert _note(client, s, "Ana", "").status_code == 422
    assert _note(client, s, "Ana", "x" * 501).status_code == 422
    assert client.post(f"/v1/plans/{s['plan_id']}/memories", data={"text": "hi"}).status_code == 401


def test_memories_wait_for_an_event(client):
    s = _planned(client)
    r = _note(client, s, "Ana", "can't wait")
    assert r.status_code == 409


def test_signed_media_urls(client):
    s = _event(client)
    _upload(client, s, "Ana", photo())
    url = client.get(f"/v1/plans/{s['plan_id']}/memories", headers=auth(s["tokens"]["Ana"])).json()[0]["url"]
    assert _get_media(client, url).status_code == 200
    parts = urlsplit(url)
    q = parse_qs(parts.query)
    tampered = f"{parts.path}?exp={q['exp'][0]}&sig={'0' * len(q['sig'][0])}"
    assert _get_media(client, tampered).status_code == 403
    longer = f"{parts.path}?exp={int(q['exp'][0]) + 999}&sig={q['sig'][0]}"
    assert _get_media(client, longer).status_code == 403
    key = parts.path.split("/v1/media/", 1)[1]
    expired = client.app.state.media.signed_url(key, expires_s=-5)
    assert _get_media(client, expired).status_code == 403
    assert client.get("/v1/media/../../etc/passwd?exp=9999999999&sig=x").status_code in (403, 404)


def test_recap_from_real_memories(client):
    s = _event(client)
    for name, color in (("Ana", (210, 90, 40)), ("Ben", (30, 120, 200))):
        assert _upload(client, s, name, photo(color)).status_code == 201
    assert _note(client, s, "Cy", "Ben: I'm never driving the cliff road again").status_code == 201
    assert _note(client, s, "Ana", "best dinner of my life").status_code == 201
    assert client.post(f"/v1/plans/{s['plan_id']}/recap", headers=auth(s["tokens"]["Ben"])).status_code == 403
    r = client.post(f"/v1/plans/{s['plan_id']}/recap", headers=auth(s["tokens"]["Ana"]))
    assert r.status_code == 200, r.text
    recap = client.get(f"/v1/plans/{s['plan_id']}/recap", headers=auth(s["tokens"]["Cy"])).json()
    slides = recap["slides"]
    assert len(slides) >= 3 and slides[-1]["kind"] == "next_adventure"
    assert recap["provenance"]["mode"] != "mock"
    # media come back as fresh signed URLs, never server paths
    assert recap["media"] and all(m["uri"].startswith("/api/v1/media/") for m in recap["media"])
    assert all(_get_media(client, m["uri"]).status_code == 200 for m in recap["media"])
    assert "never driving" in r.text and "/tmp" not in r.text
    view = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Cy"])).json()
    assert view["status"] == "done" and view["recap_ready"] is True


def test_recap_requires_membership(client):
    s = _event(client)
    pid = s["plan_id"]
    assert client.get(f"/v1/plans/{pid}/recap").status_code == 401
    assert client.get(f"/v1/plans/{pid}/recap", headers=auth(s["tokens"]["Ana"])).status_code == 404
    assert client.post(f"/v1/plans/{pid}/recap").status_code == 401


def test_removing_a_memory_or_a_person_deletes_their_photos(client):
    s = _event(client)
    _upload(client, s, "Ana", photo())
    _upload(client, s, "Cy", photo((10, 200, 10)))
    pid = s["plan_id"]
    items = client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Ana"])).json()
    mine = next(i for i in items if i["by"] == "Ana")
    cys = next(i for i in items if i["by"] == "Cy")
    assert client.delete(f"/v1/plans/{pid}/memories/{cys['id']}", headers=auth(s["tokens"]["Ben"])).status_code == 403
    assert client.delete(f"/v1/plans/{pid}/memories/{mine['id']}", headers=auth(s["tokens"]["Ana"])).status_code == 204
    assert _get_media(client, mine["url"]).status_code == 404
    assert client.delete(f"/v1/plans/{pid}/participants/{s['ids']['Cy']}",
                         headers=auth(s["tokens"]["Ana"])).status_code == 204
    assert _get_media(client, cys["url"]).status_code == 404
    assert client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Ana"])).json() == []


def test_too_many_photos(client, monkeypatch):
    from jump_api import memories
    monkeypatch.setattr(memories, "MAX_PHOTOS", 2)
    s = _event(client)
    assert _upload(client, s, "Ana", photo()).status_code == 201
    assert _upload(client, s, "Ana", photo()).status_code == 201
    assert _upload(client, s, "Ana", photo()).status_code == 409
    assert time.time() > 0


def test_anyone_can_leave_with_their_data(client):
    s = _event(client)
    pid = s["plan_id"]
    _upload(client, s, "Cy", photo())
    url = client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Cy"])).json()[0]["url"]
    view = client.get(f"/v1/plans/{pid}", headers=auth(s["tokens"]["Ana"])).json()
    assert view["memory_count"] == 1
    assert client.delete(f"/v1/plans/{pid}/me", headers=auth(s["tokens"]["Cy"])).status_code == 204
    assert _get_media(client, url).status_code == 404
    names = [p["name"] for p in client.get(f"/v1/plans/{pid}").json()["participants"]]
    assert names == ["Ana", "Ben"]
    ev = client.get(f"/v1/plans/{pid}", headers=auth(s["tokens"]["Ana"])).json()["event"]
    assert "Cy" not in [r["name"] for r in ev["rsvps"]]
    # the organizer deletes the plan instead of leaving it
    assert client.delete(f"/v1/plans/{pid}/me", headers=auth(s["tokens"]["Ana"])).status_code == 409


def test_leaving_removes_every_trace_of_your_answers(client, engine):
    from sqlalchemy import inspect, text
    s = _event(client)
    pid = s["plan_id"]
    assert _note(client, s, "Ben", "Ben's secret line about the cliffs").status_code == 201
    assert _upload(client, s, "Ben", photo()).status_code == 201
    assert client.post(f"/v1/plans/{pid}/recap", headers=auth(s["tokens"]["Ana"])).status_code == 200
    assert client.delete(f"/v1/plans/{pid}/me", headers=auth(s["tokens"]["Ben"])).status_code == 204
    with engine.connect() as c:
        for table in inspect(engine).get_table_names():
            for row in c.execute(text(f"SELECT * FROM {table}")):
                assert "444.44" not in str(row), table              # Ben's budget, anywhere
                assert "secret line" not in str(row), table         # Ben's message, anywhere (the recap too)
    view = client.get(f"/v1/plans/{pid}", headers=auth(s["tokens"]["Ana"])).json()
    assert view["recap_ready"] is False and view["status"] in ("proposed", "confirmed")


def test_deleting_a_memory_drops_the_recap_that_used_it(client):
    s = _event(client)
    pid = s["plan_id"]
    _note(client, s, "Ana", "first one")
    _note(client, s, "Cy", "Ana: I said what now")
    client.post(f"/v1/plans/{pid}/recap", headers=auth(s["tokens"]["Ana"]))
    items = client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Ana"])).json()
    credited = next(i for i in items if "said what now" in (i["text"] or ""))
    # Ana is credited with that line (written "Ana: ..."), so she can remove it even though Cy added it
    assert client.delete(f"/v1/plans/{pid}/memories/{credited['id']}", headers=auth(s["tokens"]["Ana"])).status_code == 204
    assert client.get(f"/v1/plans/{pid}/recap", headers=auth(s["tokens"]["Cy"])).status_code == 404


def test_photo_links_and_invites_never_carry_the_plan_link(client):
    s = _event(client)
    pid = s["plan_id"]
    _upload(client, s, "Ana", photo())
    url = client.get(f"/v1/plans/{pid}/memories", headers=auth(s["tokens"]["Ana"])).json()[0]["url"]
    assert pid not in url
    ics = client.get(f"/v1/plans/{pid}/event.ics", headers=auth(s["tokens"]["Ana"]))
    assert pid not in ics.headers["content-disposition"]
    assert _get_media(client, url.split("&sig=")[0] + "&sig=%C3%A9").status_code == 403   # odd signature, not a 500


def test_options_hold_no_per_person_satisfaction(client):
    s = _event(client)
    text = client.get(f"/v1/plans/{s['plan_id']}", headers=auth(s["tokens"]["Ben"])).text
    assert '"sat:' not in text


def test_control_characters_are_rejected(client):
    from plans_helpers import PLAN, create_plan
    assert client.post("/v1/plans", json={**PLAN, "organizer_name": "Ana\r\nATTENDEE:evil"}).status_code == 422
    org = create_plan(client)
    assert client.post(f"/v1/plans/{org['plan_id']}/join", json={"name": "Ben\u0007"}).status_code == 422


def test_recap_downloads_photos_in_parallel(tmp_path):
    import threading

    from jump_api import recap as recap_mod
    state = {"now": 0, "most": 0}
    lock = threading.Lock()

    class SlowStore:
        def get(self, key):
            with lock:
                state["now"] += 1
                state["most"] = max(state["most"], state["now"])
            time.sleep(0.05)
            with lock:
                state["now"] -= 1
            if key.endswith("bad.jpg"):
                raise OSError("unreadable")
            return b"bytes of " + key.encode()

    photos = {f"m{i}": f"folder/p{i}.jpg" for i in range(12)} | {"m_bad": "folder/bad.jpg"}
    files = recap_mod.download_photos(SlowStore(), photos, tmp_path)
    assert state["most"] > 1, "downloads overlap"
    assert set(files) == {f"m{i}" for i in range(12)}, "an unreadable photo is skipped, not fatal"
    assert files["m3"].read_bytes() == b"bytes of folder/p3.jpg"
