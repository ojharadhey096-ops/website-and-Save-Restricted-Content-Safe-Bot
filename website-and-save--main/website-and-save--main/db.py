import os
import json
import asyncio
import logging

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ConfigurationError

STORAGE = os.path.join(os.path.dirname(__file__), "data_storage.json")
logger = logging.getLogger(__name__)
_mongo_client = None
_mongo_session_collection = None


def _mongo_timeout_seconds():
    try:
        return max(0.05, float(os.environ.get("MONGO_SESSION_TIMEOUT_SECONDS", "2")))
    except ValueError:
        return 2.0


def _get_mongo_session_collection():
    global _mongo_client, _mongo_session_collection
    uri = (os.environ.get("MONGODB_URI") or os.environ.get("MONGO_DB") or "").strip()
    if not uri:
        return None
    if _mongo_session_collection is None:
        _mongo_client = AsyncIOMotorClient(uri)
        try:
            database = _mongo_client.get_default_database()
        except ConfigurationError:
            database = _mongo_client["safe_repo"]
        _mongo_session_collection = database["bot_sessions"]
    return _mongo_session_collection


async def _delete_mongo_session(user_id):
    collection = _get_mongo_session_collection()
    if collection is None:
        return
    try:
        await asyncio.wait_for(
            collection.delete_one({"_id": str(user_id)}),
            timeout=_mongo_timeout_seconds(),
        )
    except Exception as error:
        logger.warning("Could not delete MongoDB session for %s: %s", user_id, error)

def _read():
    if not os.path.exists(STORAGE):
        return {}
    with open(STORAGE, "r") as f:
        return json.load(f)

def _write(data):
    with open(STORAGE, "w") as f:
        json.dump(data, f)

async def get_data(user_id):
    data = await asyncio.to_thread(_read)
    user_data = data.get(str(user_id))
    collection = _get_mongo_session_collection()
    if collection is not None:
        try:
            mongo_data = await asyncio.wait_for(
                collection.find_one({"_id": str(user_id)}),
                timeout=_mongo_timeout_seconds(),
            )
            if mongo_data and mongo_data.get("session"):
                user_data = dict(user_data or {})
                user_data["session"] = mongo_data["session"]
        except Exception as error:
            logger.warning("Could not load MongoDB session for %s: %s", user_id, error)
    return user_data

async def _ensure_user(user_id):
    data = await asyncio.to_thread(_read)
    u = data.get(str(user_id), {})
    data[str(user_id)] = u
    await asyncio.to_thread(_write, data)
    return u

async def set_thumbnail(user_id, thumb):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["thumb"] = thumb
    await asyncio.to_thread(_write, data)

async def set_caption(user_id, caption):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["caption"] = caption
    await asyncio.to_thread(_write, data)

async def replace_caption(user_id, replace_txt, to_replace):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["replace_txt"] = replace_txt
    data[str(user_id)]["to_replace"] = to_replace
    await asyncio.to_thread(_write, data)

async def set_session(user_id, session):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["session"] = session
    await asyncio.to_thread(_write, data)

    collection = _get_mongo_session_collection()
    if collection is not None:
        try:
            await asyncio.wait_for(
                collection.update_one(
                    {"_id": str(user_id)},
                    {"$set": {"session": session}},
                    upsert=True,
                ),
                timeout=_mongo_timeout_seconds(),
            )
        except Exception as error:
            logger.warning("Could not save MongoDB session for %s: %s", user_id, error)

async def clean_words(user_id, new_clean_words):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    existing = data[str(user_id)].get("clean_words", []) or []
    updated = list(dict.fromkeys(existing + new_clean_words))
    data[str(user_id)]["clean_words"] = updated
    await asyncio.to_thread(_write, data)

async def remove_clean_words(user_id, words_to_remove):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    existing = data[str(user_id)].get("clean_words", []) or []
    data[str(user_id)]["clean_words"] = [w for w in existing if w not in words_to_remove]
    await asyncio.to_thread(_write, data)

async def set_channel(user_id, chat_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["chat_id"] = chat_id
    await asyncio.to_thread(_write, data)

async def all_words_remove(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["clean_words"] = None
    await asyncio.to_thread(_write, data)

async def remove_thumbnail(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["thumb"] = None
    await asyncio.to_thread(_write, data)

async def remove_caption(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["caption"] = None
    await asyncio.to_thread(_write, data)

async def remove_replace(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["replace_txt"] = None
    data[str(user_id)]["to_replace"] = None
    await asyncio.to_thread(_write, data)

async def remove_session(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["session"] = None
    await asyncio.to_thread(_write, data)
    await _delete_mongo_session(user_id)

async def remove_channel(user_id):
    await _ensure_user(user_id)
    data = await asyncio.to_thread(_read)
    data[str(user_id)]["chat_id"] = None
    await asyncio.to_thread(_write, data)

async def delete_session(user_id):
    data = await asyncio.to_thread(_read)
    if str(user_id) in data:
        data[str(user_id)].pop("session", None)
        await asyncio.to_thread(_write, data)
    await _delete_mongo_session(user_id)
