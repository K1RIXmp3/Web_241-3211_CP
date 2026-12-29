import base64
from contextlib import contextmanager
import csv
from io import BytesIO, StringIO

from flask import template_rendered
import pytest


ARTIST = "artist@example.com"
ADMIN = "admin@example.com"
OTHER = "other@example.test"
OTHER_PASSWORD = "local-test-password"
AVATAR = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+yfQAAAABJRU5ErkJggg==")


def sign_in(client, email=ARTIST, password="artist123"):
    return client.post("/login", data={"email": email, "password": password})


def register(client, email=OTHER):
    return client.post("/register", data={"email": email, "password": OTHER_PASSWORD, "nickname": "Test artist"})


def release_id(rows, title):
    return rows("SELECT id FROM releases WHERE title = %s", title)[0]["id"]


def release_form(title):
    return {
        "title": title, "release_type": "Сингл", "description": "Контрольное описание",
        "release_date": "2026-11-04", "status": "Черновик",
    }


@contextmanager
def rendered(app):
    captures = []
    def record(sender, template, context, **kwargs):
        captures.append(context)
    with template_rendered.connected_to(record, app):
        yield captures


@pytest.mark.requirement("FR-01")
def test_registration_creates_profile_and_rejects_duplicate(client, rows):
    first = register(client, "  OTHER@EXAMPLE.TEST ")
    assert first.status_code == 302 and first.location == "/login"
    assert register(client).status_code == 200
    accounts = rows("SELECT users.role, artists.nickname FROM users JOIN artists ON users.id = artists.user_id "
                    "WHERE users.email = %s", OTHER)
    assert len(accounts) == 1
    assert tuple(dict(accounts[0]).values()) == ("artist", "Test artist")


@pytest.mark.requirement("FR-02")
def test_login_rejects_bad_password_and_logout_clears_session(client):
    assert sign_in(client, password="invalid").status_code == 200
    assert client.get("/dashboard").location == "/login"
    assert sign_in(client).location == "/dashboard"
    assert client.get("/dashboard").status_code == 200
    assert client.get("/logout").location == "/"
    assert client.get("/dashboard").location == "/login"


@pytest.mark.requirement("FR-03")
def test_guest_artist_and_admin_permissions(mrm, client, rows):
    rid = release_id(rows, "Альбом")
    assert client.get(f"/releases/{rid}/edit").location == "/login"
    assert sign_in(client).status_code == 302
    assert client.get(f"/releases/{rid}/edit").status_code == 200
    assert client.get("/admin/users").status_code == 403
    foreign = mrm.app.test_client()
    assert register(foreign).status_code == 302
    assert sign_in(foreign, OTHER, OTHER_PASSWORD).status_code == 302
    assert foreign.get(f"/releases/{rid}/edit").status_code == 403
    admin = mrm.app.test_client()
    assert sign_in(admin, ADMIN, "admin123").status_code == 302
    assert admin.get(f"/releases/{rid}/edit").status_code == 200
    assert admin.get("/admin/users").status_code == 200


@pytest.mark.requirement("FR-04")
def test_profile_changes_persist_after_login(mrm, client, rows):
    sign_in(client)
    email = "updated@example.test"
    response = client.post("/profile", data={
        "email": email, "nickname": "Updated alias", "full_name": "Updated name",
        "bio": "Updated biography", "new_password": OTHER_PASSWORD,
        "avatar": (BytesIO(AVATAR), "avatar.png"),
    })
    assert response.location == "/profile"
    client.get("/logout")
    assert sign_in(client, email, OTHER_PASSWORD).location == "/dashboard"
    html = client.get("/profile").get_data(as_text=True)
    assert all(value in html for value in (email, "Updated alias", "Updated name", "Updated biography"))
    [row] = rows("SELECT avatar FROM artists JOIN users ON users.id = artists.user_id WHERE email = %s", email)
    assert (mrm.AVATARS_FOLDER / row["avatar"]).read_bytes() == AVATAR


@pytest.mark.requirement("FR-05")
def test_release_crud_preserves_metadata(client, rows):
    sign_in(client)
    form = release_form("Integration release")
    assert client.post("/releases/new", data=form).location == "/releases"
    rid = release_id(rows, form["title"])
    assert form["description"] in client.get(f"/releases/{rid}").get_data(as_text=True)
    updated = {**form, "title": "Edited release", "status": "Опубликован"}
    assert client.post(f"/releases/{rid}/edit", data=updated).status_code == 302
    [row] = rows("SELECT title, status, release_date FROM releases WHERE id = %s", rid)
    assert (row["title"], row["status"], str(row["release_date"])) == (
        updated["title"], updated["status"], form["release_date"],
    )
    assert client.post(f"/releases/{rid}/delete").status_code == 302
    assert client.get(f"/releases/{rid}").status_code == 404


@pytest.mark.requirement("FR-06")
def test_track_crud_preserves_release_link(client, rows):
    sign_in(client)
    rid = release_id(rows, "RALLY FUNK")
    data = {"title": "Integration track", "duration": "02:01", "genre": "Test",
            "lyrics": "Text fixture", "status": "Черновик"}
    assert client.post(f"/releases/{rid}/tracks/new", data=data).location == f"/releases/{rid}"
    [track] = rows("SELECT id, release_id, duration FROM tracks WHERE title = %s", data["title"])
    assert (track["release_id"], track["duration"]) == (rid, data["duration"])
    tid = track["id"]
    assert client.post(f"/tracks/{tid}/edit", data={**data, "title": "Edited track"}).status_code == 302
    assert "Edited track" in client.get(f"/releases/{rid}").get_data(as_text=True)
    assert client.post(f"/tracks/{tid}/delete").status_code == 302
    assert not rows("SELECT id FROM tracks WHERE id = %s", tid)


@pytest.mark.requirement("FR-08")
def test_create_list_and_delete_platform(client, rows):
    sign_in(client)
    payload = {"name": "Integration platform", "url": "https://example.test"}
    assert client.post("/platforms", data=payload).location == "/platforms"
    assert payload["name"] in client.get("/platforms").get_data(as_text=True)
    [platform] = rows("SELECT id, url FROM platforms WHERE name = %s", payload["name"])
    assert platform["url"] == payload["url"]
    assert client.post(f"/platforms/{platform['id']}/delete").status_code == 302
    assert payload["name"] not in client.get("/platforms").get_data(as_text=True)


@pytest.mark.requirement("FR-09", "FR-10")
def test_insert_statistics_and_recompute_analytics(mrm, client, rows):
    sign_in(client)
    rid = release_id(rows, "RALLY FUNK")
    track = rows("SELECT id FROM tracks WHERE release_id = %s ORDER BY id", rid)[0]["id"]
    [platform] = rows("SELECT id FROM platforms WHERE name = %s", "Spotify")
    with rendered(mrm.app) as contexts:
        assert client.get("/analytics").status_code == 200
        value = {"track_id": track, "platform_id": platform["id"], "streams_count": 1234,
                 "report_date": "2026-11-25"}
        assert client.post("/statistics/add", data=value).location == f"/releases/{rid}"
        assert client.get("/analytics").status_code == 200
    before, after = contexts
    assert after["totals"]["streams"] - before["totals"]["streams"] == 1234
    assert after["totals"]["releases_count"] == 5
    assert after["totals"]["platforms_count"] == 5
    assert len(after["popular_releases"]) <= 5
    def spotify(context):
        return next(x["streams"] for x in context["platform_stats"] if x["name"] == "Spotify")
    assert spotify(after) - spotify(before) == 1234
    [report] = rows("SELECT report_date FROM listening_statistics WHERE track_id = %s AND streams_count = %s",
                    track, 1234)
    assert str(report["report_date"]) == value["report_date"]


@pytest.mark.requirement("FR-11")
def test_guest_catalog_excludes_drafts(client, rows):
    assert "RALLY FUNK" in client.get("/").get_data(as_text=True)
    assert "DEIXA BRILHAR" not in client.get("/").get_data(as_text=True)
    assert client.get(f"/releases/{release_id(rows, 'RALLY FUNK')}").status_code == 200
    assert client.get(f"/releases/{release_id(rows, 'Альбом')}").status_code == 403


@pytest.mark.requirement("FR-12")
def test_search_combines_title_and_status(client):
    sign_in(client)
    result = client.get("/releases", query_string={"search": "rally", "status": "Опубликован"})
    assert "RALLY FUNK" in result.get_data(as_text=True)
    assert "Vibra Diferente" not in result.get_data(as_text=True)
    result = client.get("/releases", query_string={"search": "rally", "status": "Черновик"})
    assert "RALLY FUNK" not in result.get_data(as_text=True)


@pytest.mark.requirement("FR-13")
def test_csv_export_is_scoped_to_role(mrm, client):
    sign_in(client)
    other = mrm.app.test_client()
    register(other)
    sign_in(other, OTHER, OTHER_PASSWORD)
    assert other.post("/releases/new", data=release_form("Other artist release")).status_code == 302
    admin = mrm.app.test_client()
    sign_in(admin, ADMIN, "admin123")

    def export(user):
        result = user.get("/export/releases.csv")
        assert result.status_code == 200 and result.mimetype == "text/csv"
        return list(csv.reader(StringIO(result.get_data(as_text=True)), delimiter=";"))

    artist_rows, admin_rows = export(client), export(admin)
    assert artist_rows[0] == ["Артист", "Релиз", "Тип", "Дата выхода", "Статус", "Прослушивания"]
    assert "RALLY FUNK" in {row[1] for row in artist_rows[1:]}
    assert "Other artist release" not in {row[1] for row in artist_rows[1:]}
    assert "Other artist release" in {row[1] for row in admin_rows[1:]}


@pytest.mark.requirement("FR-14")
def test_admin_role_change_persists(mrm, client, rows):
    artist = mrm.app.test_client()
    sign_in(artist)
    [user] = rows("SELECT id FROM users WHERE email = %s", ARTIST)
    assert artist.get("/admin/users").status_code == 403
    sign_in(client, ADMIN, "admin123")
    assert ARTIST in client.get("/admin/users").get_data(as_text=True)
    assert client.post("/admin/users", data={"user_id": user["id"], "role": "admin"}).status_code == 302
    [updated] = rows("SELECT role FROM users WHERE id = %s", user["id"])
    assert updated["role"] == "admin"
    assert artist.get("/admin/users").status_code == 200
