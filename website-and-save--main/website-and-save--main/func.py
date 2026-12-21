#safe_repo


import math
import json
import os
import random
import time
import re
import logging
import tempfile
import threading
from pathlib import Path
from pyrogram import enums
from config import CHANNEL_ID, OWNER_ID 
from safe_repo.core import script

# Configure logging
logger = logging.getLogger(__name__)
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import cv2
from pyrogram.errors import FloodWait, InviteHashInvalid, InviteHashExpired, UserAlreadyParticipant, UserNotParticipant
import asyncio, re, os, time



async def chk_user(message, user_id):
    return 0



async def gen_link(app,chat_id):
   link = await app.export_chat_invite_link(chat_id)
   return link

async def subscribe(app, message):
    return 0



async def get_seconds(time_string):
    def extract_value_and_unit(ts):
        value = ""
        unit = ""

        index = 0
        while index < len(ts) and ts[index].isdigit():
            value += ts[index]
            index += 1

        unit = ts[index:].lstrip()

        if value:
            value = int(value)

        return value, unit

    value, unit = extract_value_and_unit(time_string)

    if unit == 's':
        return value
    elif unit == 'min':
        return value * 60
    elif unit == 'hour':
        return value * 3600
    elif unit == 'day':
        return value * 86400
    elif unit == 'month':
        return value * 86400 * 30
    elif unit == 'year':
        return value * 86400 * 365
    else:
        return 0




PROGRESS_BAR = (
    "╭─ {status} ─╮\n"
    "{spinner} {sticker} **{theme}** `{percent}%`\n"
    "📁 फ़ाइल: `{filename}` · प्रकार: `{extension}`\n"
    "🔗 {link_label} {link}\n"
    "📊 प्रगति: {bar}\n"
    "📦 `{current}` / `{total}` · ⚡ गति: `{speed}/s`\n"
    "⏳ शेष समय: `{eta}` · 🎯 `{percent}% पूरा`\n"
    "╰━━━━━━━━━━━━━━━━━━╯\n\n"
    "💬 **{extra_title}** _“{extra_line1}”_ _“{extra_line2}”_\n"
    "👤 **Save Restriction Bot By RK** · __निर्माता: Radhey Kishan Ojha__\n"
    "Safe Repo द्वारा संचालित\n"
    "📞 [सहायता समूह](https://t.me/Radheyojha096)"
)

PROGRESS_STICKERS = [
    "🎉", "🥳", "😎", "🤩", "😍", "😇", "🤖", "👻", "💀", "🎃",
    "💩", "🤡", "👽", "🐱", "🐼", "🦊", "🐸", "🐵", "🦄", "🐳",
    "🦋", "🌻", "🍀", "🍉", "🍕", "🍩", "⚽", "🏆", "🎯", "🎁",
    "💎", "🔥", "⚡", "🌈", "🚀", "🐶", "🤣", "🍔", "🫡", "🧸",
]

# Colourful gradient themes: (name, [gradient_filled..., empty])
THEME_STYLES = [
    ("🔵 नीला नियॉन",    ["🟦", "🟦", "🟦", "⬜"]),
    ("🔴 अंगारों का रंग", ["🟥", "🟧", "🟨", "⬜"]),
    ("🟢 हरा मैट्रिक्स",  ["🟩", "🟩", "⬜"]),
    ("🟡 सुनहरा",        ["🟨", "🟧", "⬜"]),
    ("🟣 बैंगनी साइबर",   ["🟪", "🟪", "⬜"]),
    ("🌈 इंद्रधनुष",      ["🟥", "🟧", "🟨", "🟩", "🟦", "🟪", "⬜"]),
    ("💎 क्रिस्टल",      ["🩵", "🩵", "⬜"]),
    ("🩷 गुलाबी चमक",    ["🩷", "🩷", "⬜"]),
    ("🟠 सूर्यास्त",      ["🟠", "🟡", "⬜"]),
    ("💚 पन्ना हरा",     ["💚", "🟢", "⬜"]),
    ("🤍 बादल",         ["🤍", "🩶", "⬛"]),
    ("💜 लैवेंडर",       ["💜", "🟣", "⬜"]),
]

# Animated spinner frames (rotates every update for a live feel)
SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

STATUS_STATES = [
    "📥 डाउनलोड जारी है",
    "📤 अपलोड जारी है",
    "🔄 प्रक्रिया जारी है",
    "🧩 फ़ाइलें जोड़ी जा रही हैं",
    "🗜 फ़ाइल संपीड़ित हो रही है",
    "✅ काम पूरा हुआ",
]

EXTRA_LINES = [
    ("💖 शायरी", "तेरी यादों का सफ़र भी कमाल है,", "फ़ाइल हो या दिल, दोनों धीरे चलते हैं।"),
    ("💖 शायरी", "आँखों में सपने और फ़ाइल में रफ़्तार,", "मंज़िल मिलेगी, बस रखो थोड़ा इंतज़ार।"),
    ("💖 शायरी", "तेरा हर संदेश नया रंग लाता है,", "हर अगला प्रतिशत मुस्कान बढ़ाता है।"),
    ("💖 शायरी", "हर कदम मंज़िल के पास ले जाता है,", "हर पल सफलता का एहसास दिलाता है।"),
    ("💖 शायरी", "फ़ाइल की तरह सफ़र भी चलता रहता है,", "कभी तेज़, कभी धीरे—पर आगे बढ़ता है।"),
    ("😂 चुटकुला", "इंटरनेट इतना धीमा था,", "घोंघे ने भी आगे निकलकर हाथ हिलाया।"),
    ("😂 चुटकुला", "सर्वर बोला, “थोड़ा और इंतज़ार”,", "नेटवर्क बोला, “बस पहुँचने ही वाला हूँ!”"),
    ("😂 चुटकुला", "फ़ाइल इतनी धीरे आ रही थी,", "पुराना फ़ोन भी बेचैन हो गया।"),
    ("😂 चुटकुला", "नेटवर्क ने कहा, “अब बस भी करो”,", "मैंने कहा, “एक आख़िरी फ़ाइल और!”"),
    ("😂 चुटकुला", "प्रगति पट्टी बोली, “काम पूरा हुआ”,", "मैंने कहा, “ज़रा मुझे भी बता देना!”"),
    ("🔥 प्रेरणा", "हर प्रतिशत तुम्हें मंज़िल के पास लाता है,", "रुको मत—तुम कर सकते हो।"),
    ("🔥 प्रेरणा", "हर बाइट एक छोटा कदम है,", "मंज़िल तुम्हारा इंतज़ार कर रही है।"),
    ("🔥 प्रेरणा", "थोड़ा-सा धैर्य और रखो,", "सफलता बस कुछ कदम दूर है।"),
    ("🔥 प्रेरणा", "हर चुनौती नया अवसर लाती है,", "हर शुरुआत नई राह दिखाती है।"),
    ("🔥 प्रेरणा", "रफ़्तार कम हो सकती है,", "लेकिन तुम्हारा हौसला नहीं।"),
    ("😎 मज़ेदार", "फ़ाइल आ रही है दोस्त,", "नेटवर्क बस चाय पीने गया है।"),
    ("😎 मज़ेदार", "प्रगति पट्टी इतनी चमकीली है,", "अपलोड भी अब मुस्कुराने लगा।"),
    ("😎 मज़ेदार", "डाउनलोड की चाल देखकर,", "कछुए ने भी तेज़ चलना शुरू किया।"),
    ("😎 मज़ेदार", "सर्वर ने पूछा, “और कितनी फ़ाइलें?”,", "मैंने कहा, “बस यह वाली… शायद!”"),
    ("😎 मज़ेदार", "प्रगति पट्टी ने तस्वीर खींची,", "बोली, “मैं पूरी—अब तुम्हारी बारी!”"),
    ("😎 मज़ेदार", "अपलोड की रफ़्तार देखकर,", "चीते ने भी अभ्यास शुरू कर दिया।"),
    ("😎 मज़ेदार", "नेटवर्क बोला, “आज बस करो”,", "मैंने कहा, “एक और काम बाकी है।”"),
    ("😎 मज़ेदार", "फ़ाइल पूरी होने का इंतज़ार,", "परीक्षा के नतीजे जैसा लगता है।"),
    ("😎 मज़ेदार", "यह प्रगति पट्टी इतनी शानदार है,", "अलग से रोशनी की ज़रूरत नहीं।"),
    ("😎 मज़ेदार", "फ़ाइल धीरे-धीरे आ रही है,", "जैसे दुकान पर लंबी कतार हो।"),
]

_PROGRESS_STYLE_LOCK = threading.Lock()
_NEXT_PROGRESS_STYLE_INDEX = random.randrange(len(THEME_STYLES))


def _next_progress_style_index() -> int:
    global _NEXT_PROGRESS_STYLE_INDEX
    with _PROGRESS_STYLE_LOCK:
        style_index = _NEXT_PROGRESS_STYLE_INDEX
        _NEXT_PROGRESS_STYLE_INDEX = (style_index + 1) % len(THEME_STYLES)
        return style_index


class ProgressSession:
    """Keep the visual style and sticker sequence unique to one transfer."""

    def __init__(self):
        self.style_index = _next_progress_style_index()
        self.stickers = random.sample(PROGRESS_STICKERS, len(PROGRESS_STICKERS))
        self.sticker_index = 0
        self.last_update = None
        self.telegram_sticker_message = None
        self.telegram_sticker_attempted = False

    def next_sticker(self) -> str:
        if self.sticker_index >= len(self.stickers):
            previous = self.stickers[-1]
            self.stickers = random.sample(PROGRESS_STICKERS, len(PROGRESS_STICKERS))
            if self.stickers[0] == previous:
                self.stickers[0], self.stickers[1] = self.stickers[1], self.stickers[0]
            self.sticker_index = 0
        sticker = self.stickers[self.sticker_index]
        self.sticker_index += 1
        return sticker


def new_progress_session() -> ProgressSession:
    return ProgressSession()


def get_progress_sticker_file_id() -> str:
    config_path = Path(
        os.environ.get(
            "PROGRESS_STICKER_CONFIG",
            os.path.join("data", "progress_sticker.json"),
        )
    ).expanduser()
    try:
        settings = json.loads(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return os.environ.get("PROGRESS_STICKER_FILE_ID", "").strip()
    if not isinstance(settings, dict):
        raise ValueError(f"Invalid progress sticker settings in {config_path}.")
    file_id = settings.get("file_id", "")
    if not isinstance(file_id, str):
        raise ValueError(f"Invalid sticker file_id in {config_path}.")
    return file_id.strip()


def set_progress_sticker_file_id(file_id: str | None) -> None:
    config_path = Path(
        os.environ.get(
            "PROGRESS_STICKER_CONFIG",
            os.path.join("data", "progress_sticker.json"),
        )
    ).expanduser()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=config_path.parent,
            prefix=f".{config_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as settings_file:
            temporary_path = settings_file.name
            json.dump({"file_id": file_id or ""}, settings_file)
            settings_file.flush()
            os.fsync(settings_file.fileno())
        os.replace(temporary_path, config_path)
    except OSError:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise


# ============================================================================
# DeathNote Sticker Cache - Separate stickers for download and upload
# ============================================================================

_STICKER_CACHE_LOCK = threading.Lock()


class DeathNoteStickerCache:
    """Cache separate DeathNote sticker file_ids for download and upload transfers.

    Reads/writes a JSON file with keys "download" and "upload". Env vars take
    precedence over the cached file. Falls back gracefully if the file is missing
    or unreadable; processing continues without stickers.
    """

    def __init__(self):
        self.config_path = Path(
            os.environ.get("STICKER_CACHE_FILE", os.path.join("data", "sticker_cache.json"))
        ).expanduser()
        self._cache = None
        self._loaded = False

    def _load(self):
        if self._loaded:
            return
        self._loaded = True
        self._cache = {"download": "", "upload": ""}
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if isinstance(data.get("download"), str):
                    self._cache["download"] = data["download"].strip()
                if isinstance(data.get("upload"), str):
                    self._cache["upload"] = data["upload"].strip()
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self._cache = {"download": "", "upload": ""}

    def _save(self):
        if self._cache is None:
            return
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.config_path.parent,
                prefix=f".{self.config_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = handle.name
                json.dump(self._cache, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, self.config_path)
        except OSError:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)
            raise

    def get_download_sticker(self) -> str:
        self._load()
        env_id = os.environ.get("DEATHNOTE_DOWNLOAD_STICKER_ID", "").strip()
        if env_id:
            return env_id
        return self._cache.get("download", "") if self._cache else ""

    def get_upload_sticker(self) -> str:
        self._load()
        env_id = os.environ.get("DEATHNOTE_UPLOAD_STICKER_ID", "").strip()
        if env_id:
            return env_id
        return self._cache.get("upload", "") if self._cache else ""

    def set_download_sticker(self, file_id: str):
        self._load()
        self._cache["download"] = (file_id or "").strip()
        with _STICKER_CACHE_LOCK:
            self._save()

    def set_upload_sticker(self, file_id: str):
        self._load()
        self._cache["upload"] = (file_id or "").strip()
        with _STICKER_CACHE_LOCK:
            self._save()


_deathnote_sticker_cache = None


def get_deathnote_sticker_cache() -> DeathNoteStickerCache:
    global _deathnote_sticker_cache
    if _deathnote_sticker_cache is None:
        _deathnote_sticker_cache = DeathNoteStickerCache()
    return _deathnote_sticker_cache


async def fetch_deathnote_sticker_set(app, set_name=None):
    """Fetch DeathNote sticker set via Telegram getStickerSet API.

    Returns (download_file_id, upload_file_id) using the first two animated
    stickers from the set. Returns (None, None) on any failure so processing
    continues without interruption.
    """
    if set_name is None:
        set_name = os.environ.get("DEATHNOTE_STICKER_SET", "DeathNote").strip()
    if not set_name:
        return None, None

    try:
        sticker_set = await app.get_sticker_set(set_name)
        stickers = getattr(sticker_set, "stickers", []) or []
        animated = [s for s in stickers if getattr(s, "is_animated", False)]
        if len(animated) >= 2:
            return animated[0].file_id, animated[1].file_id
        if len(animated) == 1:
            return animated[0].file_id, None
        if len(stickers) >= 2:
            return stickers[0].file_id, stickers[1].file_id
        if len(stickers) == 1:
            return stickers[0].file_id, None
    except Exception as error:
        logger.exception("Could not fetch DeathNote sticker set '%s': %s", set_name, error)
    return None, None


# ============================================================================
# End DeathNote Sticker Cache
# ============================================================================


def choose_progress_style(percentage: float, style_index=None) -> str:
    """Build a progress bar using one of twelve per-transfer visual styles."""
    style_index = random.randrange(len(THEME_STYLES)) if style_index is None else style_index
    style = THEME_STYLES[style_index][1]
    segments = 20
    filled = int(round((min(max(percentage, 0), 100) / 100) * segments))
    # gradient fill colours (everything except the last = empty marker)
    fills = style[:-1]
    empty = style[-1]
    bar = ""
    for i in range(segments):
        if i < filled:
            bar += fills[min(i, len(fills) - 1)]
        else:
            bar += empty
    return bar


def choose_theme(style_index=None) -> str:
    if style_index is None:
        style_index = random.randrange(len(THEME_STYLES))
    return THEME_STYLES[style_index][0]


# Module-level spinner counter for animation between updates
_spinner_index = 0


def choose_spinner() -> str:
    global _spinner_index
    frame = SPINNER_FRAMES[_spinner_index % len(SPINNER_FRAMES)]
    _spinner_index += 1
    return frame


def choose_status(ud_type: str, percentage: float) -> str:
    normalized = ud_type.strip().lower()
    if percentage >= 100:
        return "✅ काम पूरा हुआ"
    if "download" in normalized or "डाउनलोड" in normalized:
        return "📥 डाउनलोड जारी है"
    if "upload" in normalized or "अपलोड" in normalized:
        return "📤 अपलोड जारी है"
    if "merge" in normalized or "मर्ज" in normalized:
        return "🧩 फ़ाइलें जोड़ी जा रही हैं"
    if "compress" in normalized or "संपीड़" in normalized:
        return "🗜 फ़ाइल संपीड़ित हो रही है"
    if "process" in normalized or "प्रक्रिया" in normalized:
        return "🔄 प्रक्रिया जारी है"
    return normalized or "🔄 काम जारी है"


# Track used extra lines to avoid repeats
_used_extra_indices = set()

def choose_extra_text() -> tuple[str, str, str]:
    """Choose a random extra text (joke/shayari/motivation) without repeating."""
    global _used_extra_indices
    
    # If all have been used, reset the set
    if len(_used_extra_indices) >= len(EXTRA_LINES):
        _used_extra_indices.clear()
    
    # Get available indices that haven't been used
    available_indices = [i for i in range(len(EXTRA_LINES)) if i not in _used_extra_indices]
    
    # Pick a random one from available
    chosen_idx = random.choice(available_indices)
    _used_extra_indices.add(chosen_idx)
    
    label, line1, line2 = EXTRA_LINES[chosen_idx]
    return label, line1, line2


def clean_link(link: str) -> str:
    if not link:
        return "उपलब्ध नहीं"
    return link.strip()


async def progress_bar(current, total, *args):
    try:
        # Extract parameters from args
        # args[0] = ud_type, args[1] = message, args[2] = start, args[3] = file_path, args[4] = source_link
        ud_type = args[0] if len(args) > 0 else "Processing..."
        message = args[1] if len(args) > 1 else None
        start = args[2] if len(args) > 2 else time.time()
        file_path = args[3] if len(args) > 3 else None
        source_link = args[4] if len(args) > 4 else None
        session = args[5] if len(args) > 5 else new_progress_session()

        if message is None:
            return

        now = time.time()
        if session.last_update is not None and now - session.last_update <= 1.0:
            return

        diff = now - start if start else 1
        percentage = 0 if total == 0 else min((current * 100) / total, 100)
        speed = 0 if diff == 0 else current / diff
        eta_seconds = 0 if speed == 0 else (total - current) / speed

        filename = os.path.basename(file_path) if file_path else "Unknown"
        extension = os.path.splitext(filename)[1][1:] if "." in filename else "unknown"
        status = choose_status(ud_type, percentage)
        theme = choose_theme(session.style_index)
        bar = choose_progress_style(percentage, session.style_index)
        spinner = choose_spinner()
        sticker = session.next_sticker()
        extra_title, extra_line1, extra_line2 = choose_extra_text()
        link = clean_link(source_link)

        # Determine if this is download or upload based on ud_type
        if "download" in ud_type.lower() or "डाउनलोड" in ud_type:
            link_label = "स्रोत:"
        elif "upload" in ud_type.lower() or "अपलोड" in ud_type:
            link_label = "गंतव्य:"
        else:
            link_label = "लिंक:"

        # Pick a status emoji for the animated spinner
        if percentage >= 100:
            spinner = "✅"
        elif "upload" in ud_type.lower() or "अपलोड" in ud_type:
            spinner = "📤"
        elif "download" in ud_type.lower() or "डाउनलोड" in ud_type:
            spinner = "📥"

        text = PROGRESS_BAR.format(
            status=status,
            spinner=spinner,
            sticker=sticker,
            filename=filename,
            extension=extension,
            link_label=link_label,
            link=link,
            bar=bar,
            percent=round(percentage, 1),
            current=humanbytes(current),
            total=humanbytes(total),
            speed=humanbytes(speed),
            eta=convert(int(eta_seconds)),
            theme=theme,
            extra_title=extra_title,
            extra_line1=extra_line1,
            extra_line2=extra_line2,
        )

        await message.edit_text(text=text)
        # Select DeathNote sticker based on transfer type (download vs upload).
        # Never mix download and upload stickers.
        is_download = "download" in ud_type.lower() or "डाउनलोड" in ud_type
        sticker_cache = get_deathnote_sticker_cache()
        deathnote_file_id = (
            sticker_cache.get_download_sticker()
            if is_download
            else sticker_cache.get_upload_sticker()
        )
        sticker_file_id = deathnote_file_id or get_progress_sticker_file_id()
        if sticker_file_id and not session.telegram_sticker_attempted:
            session.telegram_sticker_attempted = True
            try:
                session.telegram_sticker_message = await message.reply_sticker(
                    sticker_file_id
                )
            except Exception:
                logger.exception("Could not send the configured progress sticker.")
        if percentage >= 100 and session.telegram_sticker_message is not None:
            try:
                await session.telegram_sticker_message.delete()
            except Exception:
                logger.exception("Could not remove the completed progress sticker.")
            session.telegram_sticker_message = None
        session.last_update = now
    except Exception as e:
        logger.exception("Progress bar update failed: %s", e)


async def show_completion_ui(message, file_path, total_time, file_size):
    """Show completion UI after successful download/upload"""
    try:
        filename = os.path.basename(file_path) if file_path else "Unknown"
        completion_text = f"""
✅ **डाउनलोड पूरा हुआ**
📁 **फ़ाइल सफलतापूर्वक सहेजी गई**

📄 **फ़ाइल:** `{filename}`
📦 **आकार:** {humanbytes(file_size)}
⚡ **कुल समय:** {convert(int(total_time))}
🎉 **अब खोल सकते हैं**

निर्माता: Radhey Kishan Ojha · Save Restriction Bot By RK
📞 सहायता: https://t.me/Radheyojha096

"""
        await message.edit_text(completion_text)
    except Exception as e:
        logger.error(f"Completion UI error: {e}")
        pass

def humanbytes(size):
    if not size:
        return "0 B"
    power = 2**10
    n = 0
    Dic_powerN = {0: ' ', 1: 'K', 2: 'M', 3: 'G', 4: 'T'}
    while size > power:
        size /= power
        n += 1
    return str(round(size, 2)) + " " + Dic_powerN[n] + 'B'

def TimeFormatter(milliseconds: int) -> str:
    seconds, milliseconds = divmod(int(milliseconds), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    days, hours = divmod(hours, 24)
    tmp = ((str(days) + "d, ") if days else "") + \
        ((str(hours) + "h, ") if hours else "") + \
        ((str(minutes) + "m, ") if minutes else "") + \
        ((str(seconds) + "s, ") if seconds else "") + \
        ((str(milliseconds) + "ms, ") if milliseconds else "")
    return tmp[:-2] 



def convert(seconds):
    seconds = seconds % (24 * 3600)
    hour = seconds // 3600
    seconds %= 3600
    minutes = seconds // 60
    seconds %= 60      
    return "%d:%02d:%02d" % (hour, minutes, seconds)




async def userbot_join(userbot, invite_link):
    try:
        await userbot.join_chat(invite_link)
        return "Successfully joined the Channel"
    except UserAlreadyParticipant:
        return "User is already a participant."
    except (InviteHashInvalid, InviteHashExpired):
        return "Could not join. Maybe your link is expired or Invalid."
    except FloodWait:
        return "Too many requests, try again later."
    except Exception as e:
        print(e)
        return "Could not join, try joining manually."
    


def get_link(string):
    if not isinstance(string, str) or not string.strip():
        return False

    # Handles https://, http://, www., bare t.me, username.t.me, and tg:// / tg: deep links
    regex = r"(?i)\b((?:https?://|tg://|tg:|www\d{0,3}[.]|[a-z0-9.\-]+[.][a-z]{2,4}/)(?:[^\s()<>]+|\(([^\s()<>]+|(\([^\s()<>]+\)))*\))+(?:\(([^\s()<>]+|(\([^\s()<>]+\)))*\)|[^\s`!()\[\]{};:'\".,<>?«»“”‘’]))"
    url = re.findall(regex, string)
    try:
        link = [x[0] for x in url][0]
        if link:
            return link
        else:
            return False
    except Exception:
        return False


def get_message_link(message):
    """Extract a link from a message's text or media caption."""
    return get_link(
        getattr(message, "text", None) or getattr(message, "caption", None)
    )


def parse_telegram_link(link: str):
    """Parse ANY Telegram link into (chat_id, message_id, thread_id, is_story).

    Handles every official + commonly seen Telegram link format:

      Hosts:  t.me  telegram.me  telegram.dog  k.t.me  (and username.t.me)
      Schemes: https://  http://  tg://  tg:  (no scheme)
      Paths:
        - t.me/username/123               public chat message
        - t.me/c/123456789/123            private channel message
        - t.me/c/-100123456789/123        private channel message
        - t.me/c/-100123456789/TOPIC/123  supergroup topic/thread message
        - t.me/username/TOPIC/123         public supergroup topic message
        - t.me/username/123?thread=TOPIC  topic via query param
        - t.me/username/123?comment=456   comment under a post
        - t.me/b/botname/123              bot message via t.me/b/
        - t.me/username/s/123             story (public)
        - t.me/c/123456789/s/123          story (private channel)
        - username.t.me/123               alternate host form

    Returns (chat_id, message_id, thread_id, is_story). chat_id/message_id
    may be None when not determinable. thread_id is the topic id for threads.
    """
    if not link:
        return None, None, None, False

    # Strip any accidental text before "https://"
    https_pos = link.find("https://")
    if https_pos == -1:
        https_pos = link.find("http://")
    if https_pos > 0:
        link = link[https_pos:]
    elif https_pos == -1:
        # No scheme found; prepend https:// if it looks like a t.me link
        stripped = link.strip()
        if stripped.startswith("t.me/") or stripped.startswith("telegram.me/"):
            link = "https://" + stripped

    link = link.strip()

    # tg:// / tg: deep-link scheme -> normalise to https t.me
    if link.startswith("tg://"):
        link = "https://" + link[5:]
    elif link.startswith("tg:"):
        link = "https://" + link[3:]

    # Strip fragment, then split off query
    parsed = link.split("#")[0]
    query = ""
    if "?" in parsed:
        parsed, query = parsed.split("?", 1)

    # Remove scheme
    for prefix in ("https://", "http://"):
        if parsed.startswith(prefix):
            parsed = parsed[len(prefix):]
    parsed = parsed.replace("www.", "")

    # Strip known Telegram hosts (including username.t.me form)
    # Order matters: longest/specific first.
    hosts = (
        "telegram.dog/", "telegram.me/", "k.t.me/", "t.me/",
        ".t.me/",  # suffix form: username.t.me
    )
    path = parsed
    lowered = parsed.lower()
    if lowered.startswith(hosts[0]):
        path = parsed[len(hosts[0]):]
    elif lowered.startswith(hosts[1]):
        path = parsed[len(hosts[1]):]
    elif lowered.startswith(hosts[2]):
        path = parsed[len(hosts[2]):]
    elif lowered.startswith(hosts[3]):
        path = parsed[len(hosts[3]):]
    elif ".t.me/" in lowered:
        # username.t.me/...  -> keep username as chat, drop .t.me
        head, tail = parsed.split("/", 1)
        chat = head[:-5] if head.endswith(".t.me") else head
        path = chat + "/" + tail

    # tg://resolve?domain=NAME&post=ID  (deep link with post param)
    if path == "resolve":
        from urllib.parse import parse_qs
        qs = parse_qs(query if query else "")
        dom = qs.get("domain", [None])[0]
        post = qs.get("post", [None])[0]
        if dom and post and post.isdigit():
            return dom, int(post), None, False
        # fall through to generic handling if not a post link

    parts = [p for p in path.split("/") if p]

    # Story link: .../s/ID  (public or private)
    if len(parts) >= 2 and parts[-2] == "s":
        chat_parts = parts[:-2]
        chat = "/".join(chat_parts) if chat_parts else None
        try:
            story_id = int(parts[-1])
        except ValueError:
            return None, None, None, False
        return chat, story_id, None, True

    # t.me/b/botname/ID
    if parts and parts[0] == "b" and len(parts) >= 3:
        chat = parts[1]
        try:
            msg_id = int(parts[2])
        except ValueError:
            return None, None, None, False
        return chat, msg_id, None, False

    # t.me/c/CHANNEL/...  (private channel / supergroup)
    if parts and parts[0] == "c" and len(parts) >= 3:
        raw = parts[1]
        if raw.startswith("-100"):
            chat = int(raw)
        elif raw.lstrip("-").isdigit():
            chat = int("-100" + raw.lstrip("-"))
        else:
            chat = raw
        rest = parts[2:]
        return _resolve_thread_and_msg(chat, rest, query)

    # Public chat / supergroup: t.me/username/ID  or  /TOPIC/ID
    if len(parts) >= 2:
        chat = parts[0]
        rest = parts[1:]
        return _resolve_thread_and_msg(chat, rest, query)

    return None, None, None, False


def _resolve_thread_and_msg(chat, rest, query):
    """Resolve (chat, message_id, thread_id) from the path parts after chat."""
    thread_id = None

    if query:
        for kv in query.split("&"):
            if "=" not in kv:
                continue
            k, v = kv.split("=", 1)
            if k == "thread" and v.isdigit():
                thread_id = int(v)
            if k == "comment" and v.isdigit() and len(rest) == 1:
                return chat, int(v), thread_id, False

    if len(rest) == 1:
        try:
            return chat, int(rest[0]), thread_id, False
        except ValueError:
            return chat, None, thread_id, False

    if len(rest) >= 2:
        try:
            topic = int(rest[0])
            msg = int(rest[1])
            return chat, msg, topic, False
        except ValueError:
            try:
                return chat, int(rest[-1]), thread_id, False
            except ValueError:
                return chat, None, thread_id, False

    return chat, None, thread_id, False


def video_metadata(file):
    default_values = {'width': 1, 'height': 1, 'duration': 1}
    try:
        vcap = cv2.VideoCapture(file)
        if not vcap.isOpened():
            return default_values  # Return defaults if video cannot be opened

        width = round(vcap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = round(vcap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = vcap.get(cv2.CAP_PROP_FPS)
        frame_count = vcap.get(cv2.CAP_PROP_FRAME_COUNT)

        if fps <= 0:
            return default_values  # Return defaults if FPS value is zero or negative

        duration = round(frame_count / fps)
        if duration <= 0:
            return default_values  # Return defaults if duration is zero or negative

        vcap.release()
        return {'width': width, 'height': height, 'duration': duration}

    except Exception as e:
        print(f"Error in video_metadata: {e}")
        return default_values
    
def hhmmss(seconds):
    return time.strftime('%H:%M:%S',time.gmtime(seconds))

async def screenshot(video, duration, sender):
    custom_thumbnail = f'{sender}.jpg'
    if os.path.exists(custom_thumbnail):
        frame = cv2.imread(custom_thumbnail)
        if frame is not None:
            return _store_thumbnail_frame(frame)
        logger.warning("Saved thumbnail for user %s is not a readable image", sender)

    temporary_output = tempfile.NamedTemporaryFile(prefix="thumbnail_", suffix=".jpg", delete=False)
    thumbnail_path = temporary_output.name
    temporary_output.close()
    os.remove(thumbnail_path)

    best_frame = None
    best_brightness = -1
    last_error = ""
    try:
        length = max(0, float(duration or 0))
        timestamps = [length * fraction for fraction in (0.1, 0.35, 0.6, 0.85)]
        if length == 0:
            timestamps = [0, 1, 2, 3]
        for timestamp in timestamps:
            if os.path.exists(thumbnail_path):
                os.remove(thumbnail_path)
            process = await asyncio.create_subprocess_exec(
                "ffmpeg", "-ss", f"{timestamp:.3f}", "-i", video,
                "-frames:v", "1", "-vf",
                "scale=320:320:force_original_aspect_ratio=decrease",
                "-q:v", "4", "-y", thumbnail_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await process.communicate()
            last_error = stderr.decode(errors="replace").strip()
            if process.returncode != 0 or not os.path.isfile(thumbnail_path):
                continue
            frame = cv2.imread(thumbnail_path)
            if frame is None:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness = cv2.mean(gray)[0]
            if brightness > best_brightness:
                best_frame = frame
                best_brightness = brightness
            if brightness >= 12:
                break
    except FileNotFoundError:
        logger.warning("ffmpeg not available, skipping screenshot generation")
        return None
    except Exception:
        if thumbnail_path and os.path.exists(thumbnail_path):
            os.remove(thumbnail_path)
        raise

    if thumbnail_path and os.path.exists(thumbnail_path):
        os.remove(thumbnail_path)
    if best_frame is not None:
        return _store_thumbnail_frame(best_frame)

    logger.warning("Could not extract a video thumbnail: %s", last_error)
    return None


def _store_thumbnail_frame(frame):
    height, width = frame.shape[:2]
    if not width or not height:
        return None
    scale = min(320 / width, 320 / height, 1)
    if scale < 1:
        frame = cv2.resize(
            frame,
            (max(1, round(width * scale)), max(1, round(height * scale))),
            interpolation=cv2.INTER_AREA,
        )

    for quality in (85, 75, 65, 55, 45):
        success, encoded = cv2.imencode(
            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality]
        )
        if success and len(encoded) <= 200 * 1024:
            output = tempfile.NamedTemporaryFile(prefix="thumbnail_", suffix=".jpg", delete=False)
            try:
                output.write(encoded.tobytes())
                return output.name
            finally:
                output.close()
    logger.warning("Could not encode a Telegram-sized thumbnail")
    return None
