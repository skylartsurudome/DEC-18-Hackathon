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
