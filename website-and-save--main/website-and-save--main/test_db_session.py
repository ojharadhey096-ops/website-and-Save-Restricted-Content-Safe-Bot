import asyncio

import db


def test_local_session_persists_and_deletes(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "STORAGE", str(tmp_path / "data_storage.json"))

    asyncio.run(db.set_session(123, "saved-session"))

    assert asyncio.run(db.get_data(123))["session"] == "saved-session"

    asyncio.run(db.delete_session(123))
    assert "session" not in asyncio.run(db.get_data(123))
