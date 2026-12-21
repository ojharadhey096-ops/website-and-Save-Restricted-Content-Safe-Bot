import asyncio

import db


class FakeSessionCollection:
    def __init__(self):
        self.document = None

    async def update_one(self, _filter, update, upsert=False):
        assert upsert is True
        self.document = {"session": update["$set"]["session"]}

    async def find_one(self, _filter):
        return self.document

    async def delete_one(self, _filter):
        self.document = None


def test_mongo_session_survives_local_storage_removal(monkeypatch, tmp_path):
    collection = FakeSessionCollection()
    monkeypatch.setattr(db, "_get_mongo_session_collection", lambda: collection)
    monkeypatch.setattr(db, "STORAGE", str(tmp_path / "data_storage.json"))

    asyncio.run(db.set_session(123, "saved-session"))
    (tmp_path / "data_storage.json").unlink()

    assert asyncio.run(db.get_data(123))["session"] == "saved-session"

    asyncio.run(db.delete_session(123))
    assert collection.document is None


def test_mongo_session_lookup_times_out_without_blocking_login(monkeypatch, tmp_path):
    class HangingCollection:
        async def find_one(self, _filter):
            await asyncio.Event().wait()

    monkeypatch.setattr(db, "_get_mongo_session_collection", lambda: HangingCollection())
    monkeypatch.setattr(db, "STORAGE", str(tmp_path / "data_storage.json"))
    monkeypatch.setenv("MONGO_SESSION_TIMEOUT_SECONDS", "0.05")

    async def run_lookup():
        return await asyncio.wait_for(db.get_data(123), timeout=0.2)

    assert asyncio.run(run_lookup()) is None


def test_mongo_session_save_times_out_without_blocking_login(monkeypatch, tmp_path):
    class HangingCollection:
        async def update_one(self, *_args, **_kwargs):
            await asyncio.Event().wait()

    monkeypatch.setattr(db, "_get_mongo_session_collection", lambda: HangingCollection())
    monkeypatch.setattr(db, "STORAGE", str(tmp_path / "data_storage.json"))
    monkeypatch.setenv("MONGO_SESSION_TIMEOUT_SECONDS", "0.05")

    async def run_save():
        await asyncio.wait_for(db.set_session(123, "saved-session"), timeout=0.2)

    asyncio.run(run_save())
