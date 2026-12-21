import asyncio
from types import SimpleNamespace

from pyrogram import filters

from safe_repo.core import workers
import db as db_module
import safe_repo.modules.login as login


class FakeWorkerManager:
    def __init__(self):
        self.claims = []

    async def claim_command_update(self, command, chat_id, message_id):
        self.claims.append((command, chat_id, message_id))
        return len(self.claims) == 1


class FakeMessage:
    def __init__(self):
        self.id = 50
        self.from_user = SimpleNamespace(id=123)
        self.chat = SimpleNamespace(id=123)
        self.command = ["login"]
        self.replies = []

    async def reply_text(self, text):
        self.replies.append(text)


class FakeClient:
    def __init__(self):
        self.ask_calls = 0

    async def ask(self, _chat_id, _text, **_kwargs):
        self.ask_calls += 1
        return SimpleNamespace(text="invalid")


class FakeTelegramClient:
    is_connected = False

    def __init__(self, *_args):
        pass

    async def connect(self):
        pass

    async def send_code(self, _phone_number):
        raise login.PhoneNumberInvalid


def test_command_guard_extracts_combined_command_filter():
    command_filter = filters.command("queue") & filters.private

    assert workers._command_names_from_filter(command_filter) == {"queue"}


def test_duplicate_login_update_is_processed_once(monkeypatch):
    manager = FakeWorkerManager()
    client = FakeClient()
    message = FakeMessage()

    async def subscribe(_client, _message):
        return 0

    monkeypatch.setattr(workers, "get_worker_manager", lambda: manager)
    monkeypatch.setattr(login, "subscribe", subscribe)
    monkeypatch.setattr(login, "Client", FakeTelegramClient)

    asyncio.run(login.generate_session(client, message))
    asyncio.run(login.generate_session(client, message))

    assert manager.claims == [
        ("login", 123, 50),
        ("login", 123, 50),
    ]
    assert client.ask_calls == 1
    assert message.replies == [
        "📲 Sending OTP...",
        "❌ Invalid phone number. Include the country code, for example +1...",
    ]


def test_login_claim_failure_still_sends_response(monkeypatch):
    client = FakeClient()
    message = FakeMessage()

    async def subscribe(_client, _message):
        return 0

    class BrokenWorkerManager:
        async def claim_command_update(self, *_args):
            raise RuntimeError("worker store unavailable")

    monkeypatch.setattr(workers, "get_worker_manager", lambda: BrokenWorkerManager())
    monkeypatch.setattr(login, "subscribe", subscribe)
    monkeypatch.setattr(login, "Client", FakeTelegramClient)
    monkeypatch.setattr(login.db, "get_data", lambda _user_id: asyncio.sleep(0, result=None))

    asyncio.run(login.generate_session(client, message))

    assert client.ask_calls == 1
    assert message.replies[0] == "📲 Sending OTP..."


def test_login_mongo_timeout_still_asks_for_number(monkeypatch, tmp_path):
    class HangingCollection:
        async def find_one(self, _filter):
            await asyncio.Event().wait()

    manager = FakeWorkerManager()
    client = FakeClient()
    message = FakeMessage()

    async def subscribe(_client, _message):
        return 0

    monkeypatch.setattr(workers, "get_worker_manager", lambda: manager)
    monkeypatch.setattr(login, "subscribe", subscribe)
    monkeypatch.setattr(login, "Client", FakeTelegramClient)
    monkeypatch.setattr(db_module, "_get_mongo_session_collection", lambda: HangingCollection())
    monkeypatch.setattr(db_module, "STORAGE", str(tmp_path / "data_storage.json"))
    monkeypatch.setenv("MONGO_SESSION_TIMEOUT_SECONDS", "0.05")

    asyncio.run(login.generate_session(client, message))

    assert client.ask_calls == 1
    assert message.replies[0] == "📲 Sending OTP..."


def test_saved_session_skips_number_and_otp_prompts(monkeypatch):
    manager = FakeWorkerManager()
    client = FakeClient()
    message = FakeMessage()

    async def subscribe(_client, _message):
        return 0

    async def get_saved_session(_user_id):
        return {"session": "saved-session"}

    monkeypatch.setattr(workers, "get_worker_manager", lambda: manager)
    monkeypatch.setattr(login, "subscribe", subscribe)
    monkeypatch.setattr(login.db, "get_data", get_saved_session)

    asyncio.run(login.generate_session(client, message))

    assert client.ask_calls == 0
    assert message.replies == [
        "✅ You are already logged in. Your saved session is being reused; use /logout to log in with another account."
    ]
