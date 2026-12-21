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
