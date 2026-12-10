"""HTTP API: authentication, CRUD, validation, devices and backups."""

import datetime as dt
import json

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        r = c.post("/api/auth/login", json={"username": "admin", "password": "test-password"})
        assert r.status_code == 200
        yield c


@pytest.fixture
def anon():
    with TestClient(app) as c:
        yield c


# --------------------------------------------------------------------------
# Auth


def test_health_is_public(anon):
    assert anon.get("/api/health").json()["status"] == "ok"


@pytest.mark.parametrize("path", ["/api/persons", "/api/calendar/events", "/api/settings", "/api/devices", "/api/preview", "/api/backup/export"])
def test_admin_endpoints_require_login(anon, path):
    assert anon.get(path).status_code == 401


def test_wrong_password(anon):
    r = anon.post("/api/auth/login", json={"username": "admin", "password": "nope"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Onjuiste gebruikersnaam of wachtwoord"


def test_me(client):
    assert client.get("/api/auth/me").json()["authenticated"] is True


# --------------------------------------------------------------------------
# Persons


def test_person_crud(client):
    r = client.post("/api/persons", json={"name": "  Emma   Janssens ", "birthday_month": 3, "birthday_day": 21, "birth_year": 1991})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"] == "Emma Janssens" and p["birth_year"] == 1991 and p["date_of_birth"] == "1991-03-21"
    assert p["next_birthday"] and p["days_until"] >= 0 and p["turns"] is not None

    r = client.put(f"/api/persons/{p['id']}", json={"name": "Emma J.", "birthday_month": 3, "birthday_day": 21, "birth_year": None})
    assert r.json()["birth_year"] is None and r.json()["turns"] is None

    found = client.get("/api/persons", params={"q": "emma"}).json()
    assert [x["id"] for x in found] == [p["id"]]

    assert client.delete(f"/api/persons/{p['id']}").status_code == 204
    assert client.get(f"/api/persons/{p['id']}").status_code == 404


@pytest.mark.parametrize(
    "body,message",
    [
        ({"name": "X", "birthday_month": 2, "birthday_day": 30}, "Deze datum bestaat niet"),
        ({"name": "X", "birthday_month": 2, "birthday_day": 29, "birth_year": 2023}, "2023 is geen schrikkeljaar"),
        ({"name": "   ", "birthday_month": 1, "birthday_day": 1}, "Naam: Vul een naam in"),
        ({"name": "X", "birthday_month": 13, "birthday_day": 1}, "Maand: Waarde valt buiten het toegestane bereik"),
        ({"name": "X", "birthday_month": 1, "birthday_day": 1, "birth_year": 2090}, "De geboortedatum ligt in de toekomst"),
    ],
)
def test_person_validation_in_dutch(client, body, message):
    r = client.post("/api/persons", json=body)
    assert r.status_code == 422
    assert r.json()["detail"] == message


def test_leap_day_person(client):
    r = client.post("/api/persons", json={"name": "Femke", "birthday_month": 2, "birthday_day": 29, "birth_year": 1996})
    assert r.status_code == 201
    client.delete(f"/api/persons/{r.json()['id']}")


# --------------------------------------------------------------------------
# Events


def test_event_crud_and_occurrences(client):
    body = {
        "title": "Trouwdag",
        "event_type": "anniversary",
        "start_date": "2014-06-14",
        "recurrence_rule": "freq=yearly",
        "show_anniversary_count": True,
    }
    r = client.post("/api/calendar/events", json=body)
    assert r.status_code == 201, r.text
    ev = r.json()
    assert ev["recurrence_rule"] == "FREQ=YEARLY" and ev["source"] == "manual"

    occ = client.get("/api/calendar/occurrences", params={"start": "2027-01-01", "end": "2027-12-31"}).json()
    mine = [o for o in occ if o["event_id"] == ev["id"]]
    assert [(o["date"], o["years"]) for o in mine] == [("2027-06-14", 13)]

    r = client.put(f"/api/calendar/events/{ev['id']}", json={**body, "title": "Huwelijksverjaardag"})
    assert r.json()["title"] == "Huwelijksverjaardag"
    assert client.delete(f"/api/calendar/events/{ev['id']}").status_code == 204


@pytest.mark.parametrize(
    "patch,message",
    [
        ({"end_date": "2026-01-01", "start_date": "2026-02-01"}, "De einddatum ligt vóór de begindatum"),
        ({"recurrence_rule": "FREQ=SOMETIMES"}, "Ongeldige herhaling"),
        ({"all_day": False}, "Kies een tijdstip of maak er een hele-dag-gebeurtenis van"),
        ({"event_type": "party"}, "Ongeldige keuze"),
    ],
)
def test_event_validation(client, patch, message):
    body = {"title": "Test", "start_date": "2026-02-01", **patch}
    r = client.post("/api/calendar/events", json=body)
    assert r.status_code == 422
    assert message in r.json()["detail"]


def test_multi_day_vacation(client):
    r = client.post("/api/calendar/events", json={"title": "Ardennen", "event_type": "vacation", "start_date": "2026-10-23", "end_date": "2026-10-25"})
    ev = r.json()
    occ = client.get("/api/calendar/occurrences", params={"start": "2026-10-24", "end": "2026-10-24"}).json()
    assert any(o["event_id"] == ev["id"] and o["end_date"] == "2026-10-25" for o in occ)
    client.delete(f"/api/calendar/events/{ev['id']}")


def test_occurrence_range_limit(client):
    r = client.get("/api/calendar/occurrences", params={"start": "2026-01-01", "end": "2028-01-01"})
    assert r.status_code == 422


def test_overview(client):
    data = client.get("/api/calendar/overview").json()
    assert {"today", "today_events", "birthdays", "holidays", "important", "counts"} <= set(data)


# --------------------------------------------------------------------------
# Settings


def test_settings_roundtrip(client):
    s = client.get("/api/settings").json()
    assert s["past_days"] == 5 and s["future_days"] == 31 and s["display_theme"] == "minimal"
    r = client.put("/api/settings", json={**s, "past_days": 3, "categories": ["Familie", "familie", " Club "]})
    assert r.status_code == 200
    assert r.json()["categories"] == ["Familie", "Club"]
    client.put("/api/settings", json=s)


@pytest.mark.parametrize(
    "patch,message",
    [
        ({"timezone": "Mars/Olympus"}, "Onbekende tijdzone"),
        ({"daily_refresh_time": "25:00"}, "UU:MM"),
        ({"display_profile": "NOPE"}, "Onbekend schermprofiel"),
    ],
)
def test_settings_validation(client, patch, message):
    s = client.get("/api/settings").json()
    r = client.put("/api/settings", json={**s, **patch})
    assert r.status_code == 422 and message in r.json()["detail"]


# --------------------------------------------------------------------------
# Display & devices


def test_display_options_and_presets(client):
    opts = client.get("/api/display/options").json()
    assert {p["key"] for p in opts["profiles"]} == {"TRMNL_OG", "SEEED_EE04_7_3_SPECTRA6", "WAVESHARE_7_3_SPECTRA6"}
    assert [v["key"] for v in opts["variants"]] == ["minimal", "timeline", "typographic"]
    presets = {p["key"]: p["date"] for p in client.get("/api/display/presets").json()}
    assert presets["leapday"].endswith("-02-29")


def test_preview_plan(client):
    plan = client.get("/api/preview/plan", params={"date": "2026-12-25", "orientation": "portrait"}).json()
    assert (plan["width"], plan["height"]) == (480, 800)
    assert plan["used"] <= plan["budget"]


def test_device_flow(client, anon):
    created = client.post("/api/devices", json={"name": "Badkamerdeur", "display_model": "TRMNL_OG"}).json()
    dev_id, token = created["id"], created["token"]
    assert token.startswith("ink_") and created["width"] == 800

    assert anon.get(f"/api/device/{dev_id}/manifest").status_code == 401
    assert anon.get(f"/api/device/{dev_id}/manifest", headers={"Authorization": "Bearer wrong"}).status_code == 401
    # A valid token for one device does not grant access to another.
    assert anon.get(f"/api/device/{dev_id + 999}/manifest", headers={"Authorization": f"Bearer {token}"}).status_code == 401

    auth = {"Authorization": f"Bearer {token}"}
    r = anon.post(f"/api/device/{dev_id}/status", headers=auth, json={"battery_level": 87, "rssi": -61, "firmware_version": "0.1.0"})
    assert r.status_code == 200
    dev = next(d for d in client.get("/api/devices").json() if d["id"] == dev_id)
    assert dev["battery_level"] == 87 and dev["last_seen"]

    assert client.post(f"/api/devices/{dev_id}/refresh").json()["refresh_requested"] is True
    rotated = client.post(f"/api/devices/{dev_id}/token").json()
    assert anon.post(f"/api/device/{dev_id}/status", headers=auth, json={}).status_code == 401
    assert anon.post(f"/api/device/{dev_id}/status", headers={"Authorization": f"Bearer {rotated['token']}"}, json={}).status_code == 200
    assert client.delete(f"/api/devices/{dev_id}").status_code == 204


def test_device_follows_display_settings(client, anon):
    """Orientation and flip are set on the Display page and apply to every device."""
    created = client.post("/api/devices", json={"name": "Deur", "display_model": "SEEED_EE04_7_3_SPECTRA6"}).json()
    assert "orientation" not in created
    auth = {"Authorization": f"Bearer {created['token']}"}
    s = client.get("/api/settings").json()
    try:
        versions = []
        for orientation, flip in [("landscape", False), ("portrait", False), ("portrait", True)]:
            assert client.put("/api/settings", json={**s, "display_orientation": orientation, "display_flip": flip}).status_code == 200
            m = anon.get(f"/api/device/{created['id']}/manifest", headers=auth).json()
            assert (m["width"], m["height"], m["color_mode"]) == (800, 480, "spectra6")
            assert m["image"]["raw_size"] == 192000
            versions.append(m["image_version"])
        assert len(set(versions)) == 3  # every change triggers a redraw
    finally:
        client.put("/api/settings", json=s)
        client.delete(f"/api/devices/{created['id']}")


def test_device_status_validation(client, anon):
    created = client.post("/api/devices", json={"name": "Test"}).json()
    auth = {"Authorization": f"Bearer {created['token']}"}
    assert anon.post(f"/api/device/{created['id']}/status", headers=auth, json={"battery_level": 150}).status_code == 422
    client.delete(f"/api/devices/{created['id']}")


def test_unknown_device_profile(client):
    assert client.post("/api/devices", json={"name": "X", "display_model": "NOPE"}).status_code == 422


# --------------------------------------------------------------------------
# Backup


def test_export_import_roundtrip(client):
    p = client.post("/api/persons", json={"name": "Backup Test", "birthday_month": 5, "birthday_day": 5, "birth_year": 1980}).json()
    client.post("/api/calendar/events", json={"title": "Linked", "start_date": "2026-05-05", "related_person_id": p["id"]})
    exported = client.get("/api/backup/export").json()
    assert exported["format"] == "ink-calendar"

    client.delete(f"/api/persons/{p['id']}")
    files = {"file": ("backup.json", json.dumps(exported), "application/json")}
    r = client.post("/api/backup/import", files=files)
    assert r.status_code == 200, r.text
    names = [x["name"] for x in client.get("/api/persons").json()]
    assert "Backup Test" in names
    restored = next(x for x in client.get("/api/persons").json() if x["name"] == "Backup Test")
    linked = next(e for e in client.get("/api/calendar/events").json() if e["title"] == "Linked")
    assert linked["related_person_id"] == restored["id"]
    assert any(s["name"].endswith("-pre-restore.db") for s in client.get("/api/backup/snapshots").json())


def test_import_rejects_garbage(client):
    before = len(client.get("/api/persons").json())
    r = client.post("/api/backup/import", files={"file": ("x.json", "not json", "application/json")})
    assert r.status_code == 422
    r = client.post("/api/backup/import", files={"file": ("x.json", json.dumps({"format": "other"}), "application/json")})
    assert r.status_code == 422
    bad = {"format": "ink-calendar", "persons": [{"name": "X", "birthday_month": 2, "birthday_day": 31}]}
    r = client.post("/api/backup/import", files={"file": ("x.json", json.dumps(bad), "application/json")})
    assert r.status_code == 422
    assert len(client.get("/api/persons").json()) == before  # nothing was replaced


def test_snapshot_download_rejects_traversal(client):
    assert client.get("/api/backup/snapshots/..%2Fsecret.key").status_code == 404


def test_remove_sample_data_keeps_own_data(client):
    own = client.post("/api/persons", json={"name": "Eigen Persoon", "birthday_month": 5, "birthday_day": 1})
    assert own.status_code == 201
    added = client.post("/api/backup/sample-data").json()["added"]
    assert added > 0
    r = client.delete("/api/backup/sample-data")
    assert r.status_code == 200
    assert r.json()["removed"] == added
    names = [p["name"] for p in client.get("/api/persons").json()]
    assert "Eigen Persoon" in names
    assert not any(e["source"] == "sample" for e in client.get("/api/calendar/events").json())
    assert client.delete("/api/backup/sample-data").json()["removed"] == 0
    client.delete(f"/api/persons/{own.json()['id']}")


def test_duplicate_and_similar_endpoints(client):
    ids = []
    for name in ("Opajan", "Opa Jan", "Ilse Delait"):
        r = client.post("/api/persons", json={"name": name, "birthday_month": 12, "birthday_day": 24})
        ids.append(r.json()["id"])
    try:
        groups = client.get("/api/persons/duplicates").json()
        assert [sorted(p["name"] for p in g["persons"]) for g in groups] == [["Opa Jan", "Opajan"]]
        r = client.get("/api/persons/similar", params={"name": "OPAJAN", "birthday_month": 1, "birthday_day": 1})
        assert {m["persons"][0]["name"] for m in r.json()} == {"Opajan", "Opa Jan"}
        r = client.get("/api/persons/similar",
                       params={"name": "Ilse Delait", "birthday_month": 12, "birthday_day": 24, "exclude_id": ids[2]})
        assert r.json() == []
    finally:
        for i in ids:
            client.delete(f"/api/persons/{i}")
