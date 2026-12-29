import pytest


@pytest.mark.parametrize(("filename", "allowed"), [
    ("cover.PNG", True),
    ("cover.jpg", True),
    ("cover.exe", False),
    ("cover", False),
], ids=["uppercase-png", "jpg", "disallowed", "no-extension"])
def test_image_extension_policy(module, filename, allowed):
    assert module.allowed_file(filename, module.ALLOWED_IMAGE_EXTENSIONS) is allowed


@pytest.mark.requirement("FR-03")
@pytest.mark.parametrize(("role", "owner_id", "allowed"), [
    (None, None, False),
    ("artist", 7, True),
    ("artist", 8, False),
    ("admin", None, True),
], ids=["guest", "owner", "other-artist", "administrator"])
def test_release_edit_permission(module, monkeypatch, role, owner_id, allowed):
    monkeypatch.setattr(module, "current_user", lambda: {"role": role} if role else None)
    monkeypatch.setattr(module, "current_artist", lambda: {"id": owner_id} if owner_id else None)
    assert bool(module.can_edit_release({"artist_id": 7})) is allowed
