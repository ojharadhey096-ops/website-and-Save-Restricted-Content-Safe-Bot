import json
import hashlib
import ipaddress
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from datetime import datetime as dt, timedelta, timezone
from pathlib import Path
from typing import Optional, Dict, List
from urllib.parse import urlparse

_STREAM_CACHE_DIR = None
_CATALOG_WRITE_LOCK = threading.Lock()
_STORAGE_WRITE_LOCK = threading.Lock()
_CACHE_MIGRATIONS = set()
DEFAULT_STREAM_STORAGE_LIMIT_MB = 250
DEFAULT_STREAM_STORAGE_WARNING_PERCENT = 80
MAX_STREAM_THUMBNAIL_BYTES = 200 * 1024
STREAM_LINK_TTL_SECONDS = 24 * 60 * 60
DEFAULT_PUBLIC_BASE_URL = "https://radheyojha9.up.railway.app"
logger = logging.getLogger(__name__)


class StreamStorageLimitError(ValueError):
    """Raised when a new cached media file would exceed the persistent volume limit."""


def _get_shared_repo_dir():
    return Path(__file__).resolve().parent / "mongo"


def _get_stream_data_dir():
    data_dir = os.environ.get("STREAM_DATA_DIR")
    if not data_dir:
        return None
    path = Path(data_dir).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    (path / "uploads").mkdir(parents=True, exist_ok=True)
    return path


def _copy_file_if_missing(source, destination):
    source = Path(source)
    destination = Path(destination)
    if not source.is_file() or destination.exists():
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, destination)
        return
    except FileExistsError:
        return
    except OSError:
        pass

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".migration",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
        shutil.copy2(source, temporary_path)
        try:
            os.link(temporary_path, destination)
        except FileExistsError:
            pass
    finally:
        if temporary_path:
            temporary_path.unlink(missing_ok=True)


def _migrate_cache_files(source_dir, destination_dir):
    source_dir = Path(source_dir)
    destination_dir = Path(destination_dir)
    if not source_dir.is_dir() or source_dir.resolve() == destination_dir.resolve():
        return
    for source in source_dir.rglob("*"):
        if source.is_file():
            relative_path = source.relative_to(source_dir)
            _copy_file_if_missing(source, destination_dir / relative_path)


def _migrate_cache_files_once(source_dir, destination_dir):
    source_dir = Path(source_dir)
    if not source_dir.is_dir():
        return
    migration = (str(source_dir.resolve()), str(Path(destination_dir).resolve()))
    if migration not in _CACHE_MIGRATIONS:
        _migrate_cache_files(source_dir, destination_dir)
        _CACHE_MIGRATIONS.add(migration)


def _directory_size(directory):
    directory = Path(directory)
    if not directory.is_dir():
        return 0

    total = 0
    counted_files = set()
    for current, _, filenames in os.walk(directory, followlinks=False):
        for filename in filenames:
            path = Path(current) / filename
            if not path.is_symlink():
                file_stat = path.stat()
                identity = (file_stat.st_dev, file_stat.st_ino)
                if identity not in counted_files:
                    total += file_stat.st_size
                    counted_files.add(identity)
    return total


def _cached_video_files(cache_dir=None):
    cache_path = Path(_get_cache_dir(cache_dir))
    return sorted(
        (
            path
            for path in cache_path.iterdir()
            if path.is_file()
            and re.fullmatch(r"[a-f0-9]{32}_.+", path.name)
        ),
        key=lambda path: path.stat().st_mtime,
    )


def _remove_catalog_entry(token):
    catalog_file = Path(get_catalog_path())
    with _CATALOG_WRITE_LOCK:
        if not catalog_file.exists():
            return
        try:
            entries = json.loads(catalog_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError("The study catalog could not be read.") from error
        if not isinstance(entries, list):
            raise ValueError("The study catalog has an unsupported format.")
        filtered = [
            entry
            for entry in entries
            if str((entry or {}).get("token") or "") != token
        ]
        if len(filtered) != len(entries):
            _write_catalog_unlocked(catalog_file, filtered)


def _remove_cached_video(path):
    token = path.name.split("_", 1)[0]
    path.unlink(missing_ok=True)
    (Path(_get_cache_dir()) / "thumbnails" / f"{token}.jpg").unlink(missing_ok=True)
    shutil.rmtree(
        Path(_get_cache_dir()) / ".variants" / token,
        ignore_errors=True,
    )
    _remove_catalog_entry(token)


def cleanup_old_stream_files(max_remove=None):
    """Remove the oldest cached videos and matching catalog entries."""
    if max_remove is None:
        max_remove = _get_daily_cleanup_count()
    if max_remove < 0:
        raise ValueError("max_remove must be a non-negative integer.")
    with _STORAGE_WRITE_LOCK:
        removed = 0
        for path in _cached_video_files():
            if removed >= max_remove:
                break
            _remove_cached_video(path)
            removed += 1
    return removed


def _evict_for_stream_capacity(required_bytes):
    """Evict oldest cache files until a new file fits the 250 MB limit."""
    data_dir = _get_stream_data_dir()
    if not data_dir:
        return
    limit_bytes = _get_storage_limit_bytes()
    used_bytes = _directory_size(data_dir)
    for path in _cached_video_files():
        if used_bytes + required_bytes <= limit_bytes:
            return
        file_size = path.stat().st_size
        _remove_cached_video(path)
        used_bytes -= file_size


def _get_storage_limit_bytes():
    raw_limit = os.environ.get(
        "STREAM_STORAGE_LIMIT_MB", str(DEFAULT_STREAM_STORAGE_LIMIT_MB)
    )
    try:
        limit_mb = int(raw_limit)
    except (TypeError, ValueError) as error:
        raise ValueError("STREAM_STORAGE_LIMIT_MB must be a positive integer.") from error
    if limit_mb <= 0:
        raise ValueError("STREAM_STORAGE_LIMIT_MB must be a positive integer.")
    return limit_mb * 1024 * 1024


def _get_daily_cleanup_count():
    raw_count = os.environ.get("STREAM_DAILY_CLEANUP_COUNT", "2")
    try:
        count = int(raw_count)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "STREAM_DAILY_CLEANUP_COUNT must be a non-negative integer."
        ) from error
    if count < 0:
        raise ValueError(
            "STREAM_DAILY_CLEANUP_COUNT must be a non-negative integer."
        )
    return count


def _get_storage_warning_percent():
    raw_percent = os.environ.get(
        "STREAM_STORAGE_WARNING_PERCENT",
        str(DEFAULT_STREAM_STORAGE_WARNING_PERCENT),
    )
    try:
        percent = int(raw_percent)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "STREAM_STORAGE_WARNING_PERCENT must be an integer from 1 to 100."
        ) from error
    if not 1 <= percent <= 100:
        raise ValueError("STREAM_STORAGE_WARNING_PERCENT must be an integer from 1 to 100.")
    return percent


def get_stream_storage_status():
    """Return persistent stream storage usage and the configured capacity."""
    data_dir = _get_stream_data_dir()
    if data_dir:
        roots = [data_dir]
        uploads_dir = data_dir / "uploads"
    else:
        roots = [Path(get_catalog_path()).parent, Path(_get_cache_dir())]
        uploads_dir = Path(_get_cache_dir())

    unique_roots = []
    for root in roots:
        resolved_root = root.resolve()
        if not any(
            resolved_root == existing or existing in resolved_root.parents
            for existing in unique_roots
        ):
            unique_roots.append(resolved_root)

    used_bytes = sum(_directory_size(root) for root in unique_roots)
    limit_bytes = _get_storage_limit_bytes()
    usage_percent = round(used_bytes * 100 / limit_bytes, 1)
    return {
        "used_bytes": used_bytes,
        "limit_bytes": limit_bytes,
        "used_mb": round(used_bytes / (1024 * 1024), 1),
        "limit_mb": limit_bytes // (1024 * 1024),
        "usage_percent": usage_percent,
        "warning": usage_percent >= _get_storage_warning_percent(),
        "uploads_dir": str(uploads_dir),
    }


def _get_cache_dir(cache_dir=None):
    global _STREAM_CACHE_DIR

    if cache_dir:
        _STREAM_CACHE_DIR = str(Path(cache_dir).expanduser())
        return _STREAM_CACHE_DIR

    env_dir = os.environ.get("STREAM_CACHE_DIR")
    if env_dir:
        cache_path = Path(env_dir).expanduser()
    elif data_dir := _get_stream_data_dir():
        cache_path = data_dir / "uploads"
        _migrate_cache_files_once(data_dir / "stream_cache", cache_path)
        _migrate_cache_files_once(
            Path(__file__).resolve().parent / "stream_cache",
            cache_path,
        )
    elif _STREAM_CACHE_DIR:
        cache_path = Path(_STREAM_CACHE_DIR)
    else:
        cache_path = Path(__file__).resolve().parent / "stream_cache"

    cache_path.mkdir(parents=True, exist_ok=True)
    return str(cache_path)


def get_public_base_url(base_url=None):
    if base_url:
        value = base_url.strip()
    else:
        env_names = (
            "PUBLIC_BASE_URL",
            "RAILWAY_PUBLIC_DOMAIN",
            "RAILWAY_STATIC_URL",
            "RENDER_EXTERNAL_URL",
            "WEBSITE_URL",
            "APP_URL",
            "BASE_URL",
        )
        value = ""
        for name in env_names:
            candidate = os.environ.get(name, "").strip()
            if not candidate:
                continue
            if not candidate.startswith(("http://", "https://")):
                candidate = f"https://{candidate}"
            try:
                parsed = urlparse(candidate)
            except ValueError:
                continue
            hostname = (parsed.hostname or "").lower()
            if (
                parsed.scheme not in {"http", "https"}
                or not hostname
                or hostname in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
                or hostname.endswith((".local", ".internal", ".railway.internal"))
            ):
                continue
            try:
                if not ipaddress.ip_address(hostname).is_global:
                    continue
            except ValueError:
                pass
            value = candidate
            break
        if not value:
            value = DEFAULT_PUBLIC_BASE_URL

    if value:
        if not value.startswith(("http://", "https://")):
            value = f"https://{value}"
        parsed = urlparse(value)
        hostname = (parsed.hostname or "").lower()
        if hostname == "radheyojha9.up.railway.app":
            return f"https://{hostname}"
        return value.rstrip("/")

    return "http://127.0.0.1:5000"


def is_public_base_url_configured():
    """Return whether a non-local public website URL is configured."""
    parsed = urlparse(get_public_base_url())
    hostname = (parsed.hostname or "").lower()
    return (
        parsed.scheme in {"http", "https"}
        and bool(hostname)
        and hostname not in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
    )


def get_stream_link_expiry(entry):
    """Return a stream link's UTC expiry time, or None for legacy permanent links."""
    expires_at = str((entry or {}).get("expires_at") or "").strip()
    if not expires_at:
        return None
    try:
        parsed = dt.fromisoformat(expires_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def is_stream_link_expired(entry, now=None):
    """Return whether a generated link has passed its 24-hour validity period."""
    expires_at = get_stream_link_expiry(entry)
    if expires_at is None:
        return False
    current_time = now or dt.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)
    return current_time.astimezone(timezone.utc) >= expires_at


def stream_link_expiry_iso():
    """Create the UTC expiry timestamp for a newly generated website link."""
    return (
        dt.now(timezone.utc) + timedelta(seconds=STREAM_LINK_TTL_SECONDS)
    ).isoformat()


def create_stream_thumbnail(source_path, token, base_url=None):
    """Create a small persistent thumbnail for a video when ffmpeg is available."""
    token = str(token or "")
    if (
        not source_path
        or not os.path.isfile(source_path)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", token)
        or Path(source_path).suffix.lower()
        not in {".mp4", ".m4v", ".mov", ".mkv", ".webm"}
    ):
        return ""

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        logger.warning("ffmpeg is unavailable; skipping stream thumbnail for %s", token)
        return ""

    base_url = get_public_base_url(base_url)
    thumbnail_dir = Path(_get_cache_dir()) / "thumbnails"
    thumbnail_dir.mkdir(parents=True, exist_ok=True)
    thumbnail_path = thumbnail_dir / f"{token}.jpg"
    if thumbnail_path.is_file():
        return f"{base_url}/thumbnail/{token}"

    temporary_path = thumbnail_dir / f".{token}.{uuid.uuid4().hex}.tmp.jpg"
    try:
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                "1",
                "-i",
                str(source_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=480:-2",
                "-q:v",
                "7",
                "-y",
                str(temporary_path),
            ],
            check=True,
            capture_output=True,
            timeout=45,
        )
    except (OSError, subprocess.SubprocessError) as error:
        logger.warning("Could not create stream thumbnail for %s: %s", token, error)
        temporary_path.unlink(missing_ok=True)
        return ""

    if not temporary_path.is_file() or temporary_path.stat().st_size > MAX_STREAM_THUMBNAIL_BYTES:
        logger.warning("Stream thumbnail for %s is missing or exceeds the size limit", token)
        temporary_path.unlink(missing_ok=True)
        return ""

    data_dir = _get_stream_data_dir()
    with _STORAGE_WRITE_LOCK:
        if data_dir:
            thumbnail_size = temporary_path.stat().st_size
            used_bytes = _directory_size(data_dir)
            try:
                temporary_path.resolve().relative_to(data_dir.resolve())
            except ValueError:
                pass
            else:
                used_bytes -= thumbnail_size
            if used_bytes + thumbnail_size > _get_storage_limit_bytes():
                logger.warning("Not enough persistent storage for stream thumbnail %s", token)
                temporary_path.unlink(missing_ok=True)
                return ""
        os.replace(temporary_path, thumbnail_path)

    return f"{base_url}/thumbnail/{token}"


def get_stream_thumbnail_path(token):
    """Return a thumbnail path only for a safe token with an existing image."""
    token = str(token or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", token):
        return None
    thumbnail_path = Path(_get_cache_dir()) / "thumbnails" / f"{token}.jpg"
    return str(thumbnail_path) if thumbnail_path.is_file() else None


def _get_max_stream_file_size_bytes(max_size_mb=None):
    if max_size_mb is not None:
        try:
            return int(max_size_mb) * 1024 * 1024
        except (TypeError, ValueError):
            return 5000 * 1024 * 1024

    env_value = os.environ.get("MAX_STREAM_FILE_SIZE_MB", "5000")
    try:
        return int(env_value) * 1024 * 1024
    except (TypeError, ValueError):
        return 5000 * 1024 * 1024


def save_stream_file(source_path, base_url=None, cache_dir=None, max_size_mb=None) -> Optional[Dict[str, str]]:
    """Copy a local media file into a public cache directory and return stream URLs."""
    if not source_path or not os.path.exists(source_path):
        return None

    max_bytes = _get_max_stream_file_size_bytes(max_size_mb)
    file_size = os.path.getsize(source_path)
    if file_size > max_bytes:
        return None

    cache_path = Path(_get_cache_dir(cache_dir))
    cache_path.mkdir(parents=True, exist_ok=True)
    data_dir = _get_stream_data_dir()
    token = uuid.uuid4().hex
    safe_name = os.path.basename(source_path).replace(" ", "_")
    target_path = cache_path / f"{token}_{safe_name}"
    persistent_cache = bool(
        data_dir
        and (
            cache_path.resolve() == data_dir.resolve()
            or data_dir.resolve() in cache_path.resolve().parents
        )
    )
    with _STORAGE_WRITE_LOCK:
        if persistent_cache:
            limit_bytes = _get_storage_limit_bytes()
            used_bytes = _directory_size(data_dir)
            if used_bytes + file_size > limit_bytes:
                _evict_for_stream_capacity(file_size)
                used_bytes = _directory_size(data_dir)
                if used_bytes + file_size > limit_bytes:
                    raise StreamStorageLimitError(
                        "Persistent storage limit reached "
                        f"({used_bytes / (1024 * 1024):.1f} MB used of "
                        f"{limit_bytes / (1024 * 1024):.0f} MB)."
                    )
        shutil.copy2(source_path, target_path)

    base_url = get_public_base_url(base_url)
    thumbnail_url = create_stream_thumbnail(source_path, token, base_url)
    return {
        "token": token,
        "file_path": str(target_path),
        "stream_url": f"{base_url}/stream/{token}",
        "player_url": f"{base_url}/player/{token}",
        "thumbnail_url": thumbnail_url,
    }


def get_archive_path(archive_path=None):
    """Return the path used for storing generated stream links."""
    if archive_path:
        return str(Path(archive_path).expanduser())

    env_path = os.environ.get("STREAM_LINKS_FILE")
    if env_path:
        return str(Path(env_path).expanduser())

    if data_dir := _get_stream_data_dir():
        archive_path = data_dir / "stream_links.txt"
        _copy_file_if_missing(_get_shared_repo_dir() / "stream_links.txt", archive_path)
        return str(archive_path)

    repo_dir = _get_shared_repo_dir()
    repo_dir.mkdir(parents=True, exist_ok=True)
    return str(repo_dir / "stream_links.txt")


def get_catalog_path(catalog_path=None):
    """Return the path used for storing structured stream-link catalog entries."""
    if catalog_path:
        return str(Path(catalog_path).expanduser())

    env_path = os.environ.get("STREAM_CATALOG_FILE")
    if env_path:
        return str(Path(env_path).expanduser())

    if data_dir := _get_stream_data_dir():
        catalog_path = data_dir / "stream_catalog.json"
        _copy_file_if_missing(_get_shared_repo_dir() / "stream_catalog.json", catalog_path)
        return str(catalog_path)

    repo_dir = _get_shared_repo_dir()
    repo_dir.mkdir(parents=True, exist_ok=True)
    return str(repo_dir / "stream_catalog.json")


def append_stream_link(
    player_url,
    stream_url,
    label="stream",
    archive_path=None,
    catalog_path=None,
    subject=None,
    description=None,
    title=None,
    token=None,
    category=None,
    folder=None,
    date=None,
    content_hash=None,
    thumbnail_url=None,
):
    """Append a generated stream link to a text archive file and save structured metadata."""
    archive_file = Path(get_archive_path(archive_path))
    archive_file.parent.mkdir(parents=True, exist_ok=True)
    stamp = dt.now().strftime("%Y-%m-%d %H:%M:%S")
    catalog_file = Path(get_catalog_path(catalog_path))
    catalog_file.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": stamp,
        "date": date or dt.now().strftime("%Y-%m-%d"),
        "label": label,
        "subject": subject or "General",
        "category": category or "General",
        "description": description or "",
        "title": title or (subject or "Untitled"),
        "token": token or os.path.basename(player_url).split("/")[-1],
        "player_url": player_url,
        "stream_url": stream_url,
        "thumbnail_url": str(thumbnail_url or ""),
        "status": "approved",
        "expires_at": stream_link_expiry_iso(),
    }
    if folder:
        entry["folder"] = str(folder).strip()[:120]
    if folder:
        entry["folder"] = folder
    if folder and not any(
        line.strip().lower().startswith(("folder:", "topic:"))
        for line in entry["description"].splitlines()
    ):
        entry["description"] = f"Folder: {folder}\n{entry['description']}".strip()
    if content_hash:
        entry["content_hash"] = content_hash

    with _CATALOG_WRITE_LOCK:
        if catalog_file.exists():
            try:
                entries = json.loads(catalog_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError("The study catalog could not be read; refusing to overwrite it.") from error
            if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
                raise ValueError("The study catalog has an unsupported format.")
        else:
            entries = []

        if content_hash:
            for existing in entries:
                if existing.get("content_hash") == content_hash:
                    return {"duplicate": True, "entry": existing}
        if any(
            existing.get("token") == entry["token"]
            or (
                player_url
                and existing.get("player_url") == player_url
            )
            or (
                stream_url
                and existing.get("stream_url") == stream_url
            )
            for existing in entries
        ):
            return str(archive_file)

        entries.append(entry)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=catalog_file.parent,
                prefix=f".{catalog_file.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = handle.name
                json.dump(entries, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, catalog_file)
        except OSError:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)
            raise

    with archive_file.open("a", encoding="utf-8") as handle:
        handle.write(f"[{stamp}] {label}\n")
        handle.write(f"Player: {player_url}\n")
        handle.write(f"Stream: {stream_url}\n\n")

    return str(archive_file)


def find_stream_entry_by_content_hash(content_hash, catalog_path=None):
    """Find an existing catalog entry by its content fingerprint."""
    if not content_hash:
        return None

    catalog_file = Path(get_catalog_path(catalog_path))
    with _CATALOG_WRITE_LOCK:
        if not catalog_file.exists():
            return None
        try:
            entries = json.loads(catalog_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ValueError("The study catalog could not be read.") from error
        if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
            raise ValueError("The study catalog has an unsupported format.")

        return next(
            (entry for entry in entries if entry.get("content_hash") == content_hash),
            None,
        )


def add_telegram_stream_entry(
    telegram_url,
    title,
    description="",
    subject="General",
    category="General",
    date=None,
    content_hash=None,
    folder=None,
    base_url=None,
    catalog_path=None,
    thumbnail_source_path=None,
):
    """Create a website watch page backed by a public Telegram video embed."""
    parsed_url = urlparse(str(telegram_url or ""))
    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "t.me"
        or not re.fullmatch(r"/[A-Za-z0-9_]{5,32}/\d+", parsed_url.path)
    ):
        raise ValueError("Invalid public Telegram video URL.")

    base_url = get_public_base_url(base_url)
    base_hostname = (urlparse(base_url).hostname or "").lower()
    if base_hostname in {"", "localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        raise ValueError("PUBLIC_BASE_URL is not configured.")

    token = f"tg-{hashlib.sha256(telegram_url.encode('utf-8')).hexdigest()[:24]}"
    player_url = f"{base_url}/study/watch/{token}"
    thumbnail_url = create_stream_thumbnail(
        thumbnail_source_path,
        token,
        base_url,
    )
    catalog_file = Path(get_catalog_path(catalog_path))
    catalog_file.parent.mkdir(parents=True, exist_ok=True)
    stamp = dt.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = {
        "timestamp": stamp,
        "date": date or dt.now().strftime("%Y-%m-%d"),
        "label": "telegram_stream",
        "source": "telegram",
        "telegram_url": telegram_url,
        "subject": subject or "General",
        "category": category or "General",
        "description": description or "",
        "title": str(title or "Telegram video")[:300],
        "token": token,
        "player_url": player_url,
        "stream_url": "",
        "thumbnail_url": thumbnail_url,
        "status": "approved",
        "expires_at": stream_link_expiry_iso(),
    }
    if folder:
        entry["folder"] = str(folder).strip()[:120]
    if content_hash:
        entry["content_hash"] = content_hash

    with _CATALOG_WRITE_LOCK:
        if catalog_file.exists():
            try:
                entries = json.loads(catalog_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError("The study catalog could not be read; refusing to overwrite it.") from error
            if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
                raise ValueError("The study catalog has an unsupported format.")
        else:
            entries = []

        if content_hash:
            for existing in entries:
                if existing.get("content_hash") == content_hash:
                    return {
                        "token": existing.get("token", token),
                        "player_url": existing.get("player_url", player_url),
                        "telegram_url": existing.get("telegram_url", telegram_url),
                        "thumbnail_url": existing.get("thumbnail_url", thumbnail_url),
                        "added": False,
                        "duplicate": True,
                    }

        for existing in entries:
            if existing.get("token") == token:
                return {
                    "token": existing.get("token", token),
                    "player_url": existing.get("player_url", player_url),
                    "telegram_url": existing.get("telegram_url", telegram_url),
                    "thumbnail_url": existing.get("thumbnail_url", thumbnail_url),
                    "added": False,
                    "duplicate": True,
                }
            if (
                existing.get("source") == "telegram"
                and existing.get("telegram_url") == telegram_url
            ):
                return {
                    "token": existing.get("token", token),
                    "player_url": existing.get("player_url", player_url),
                    "telegram_url": telegram_url,
                    "thumbnail_url": existing.get("thumbnail_url", thumbnail_url),
                    "added": False,
                    "duplicate": True,
                }

        entries.append(entry)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=catalog_file.parent,
                prefix=f".{catalog_file.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = handle.name
                json.dump(entries, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, catalog_file)
        except OSError:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)
            raise

    return {
        "token": token,
        "player_url": player_url,
        "telegram_url": telegram_url,
        "thumbnail_url": thumbnail_url,
        "added": True,
        "duplicate": False,
    }


def add_youtube_catalog_entry(video_id, title, channel, base_url=None, catalog_path=None):
    """Add an official YouTube embed to the public study catalog without downloading it."""
    video_id = str(video_id or "").strip()
    if len(video_id) != 11 or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in video_id):
        raise ValueError("Invalid YouTube video ID.")

    catalog_file = Path(get_catalog_path(catalog_path))
    catalog_file.parent.mkdir(parents=True, exist_ok=True)
    token = f"yt-{video_id}"
    player_url = f"{(base_url or get_public_base_url()).rstrip('/')}/study/watch/{token}"
    stamp = dt.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = {
        "timestamp": stamp,
        "date": dt.now().strftime("%Y-%m-%d"),
        "label": "youtube_embed",
        "source": "youtube",
        "youtube_video_id": video_id,
        "youtube_url": f"https://www.youtube.com/watch?v={video_id}",
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        "subject": "YouTube",
        "category": "YouTube",
        "description": f"Folder: YouTube\nChannel: {str(channel or 'YouTube')[:150]}",
        "title": str(title or "YouTube video")[:300],
        "token": token,
        "player_url": player_url,
        "stream_url": "",
        "status": "approved",
        "folder": "YouTube",
    }

    with _CATALOG_WRITE_LOCK:
        if catalog_file.exists():
            try:
                entries = json.loads(catalog_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError("The study catalog could not be read; refusing to overwrite it.") from error
            if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
                raise ValueError("The study catalog has an unsupported format.")
        else:
            entries = []

        for existing in entries:
            if (
                existing.get("token") == token
                or (
                    existing.get("source") == "youtube"
                    and existing.get("youtube_video_id") == video_id
                )
            ):
                existing_token = str(existing.get("token") or token)
                existing_url = str(existing.get("player_url") or player_url)
                return {
                    "token": existing_token,
                    "player_url": existing_url,
                    "added": False,
                }

        entries.append(entry)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=catalog_file.parent,
                prefix=f".{catalog_file.name}.",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_path = handle.name
                json.dump(entries, handle, indent=2, ensure_ascii=False)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, catalog_file)
        except OSError:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)
            raise

    return {
        "token": token,
        "player_url": player_url,
        "added": True,
    }


def read_stream_entries(catalog_path=None):
    """Read structured stream-link entries from the catalog file."""
    catalog_file = Path(get_catalog_path(catalog_path))
    if not catalog_file.exists():
        return []
    try:
        data = json.loads(catalog_file.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def _write_catalog_unlocked(catalog_file, entries):
    if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
        raise ValueError("The study catalog has an unsupported format.")

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=catalog_file.parent,
            prefix=f".{catalog_file.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = handle.name
            json.dump(entries, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, catalog_file)
    except OSError:
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise


def write_stream_entries(entries, catalog_path=None):
    """Atomically persist catalog entries without discarding unrelated metadata."""
    catalog_file = Path(get_catalog_path(catalog_path))
    catalog_file.parent.mkdir(parents=True, exist_ok=True)
    with _CATALOG_WRITE_LOCK:
        _write_catalog_unlocked(catalog_file, entries)


def update_stream_entries(updater, catalog_path=None):
    """Apply a catalog update while excluding concurrent link-generation writes."""
    catalog_file = Path(get_catalog_path(catalog_path))
    catalog_file.parent.mkdir(parents=True, exist_ok=True)
    with _CATALOG_WRITE_LOCK:
        if catalog_file.exists():
            try:
                entries = json.loads(catalog_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as error:
                raise ValueError("The study catalog could not be read; refusing to overwrite it.") from error
            if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
                raise ValueError("The study catalog has an unsupported format.")
        else:
            entries = []
        result = updater(entries)
        _write_catalog_unlocked(catalog_file, entries)
        return result


def read_stream_links(archive_path=None):
    """Read the text archive of generated stream links."""
    archive_file = Path(get_archive_path(archive_path))
    if not archive_file.exists():
        return ""
    return archive_file.read_text(encoding="utf-8")


def get_stream_file(token):
    """Fetch a previously stored stream file by token."""
    if not token:
        return None

    cache_dir = Path(_get_cache_dir())
    cache_dir.mkdir(parents=True, exist_ok=True)

    for path in cache_dir.glob(f"{token}_*"):
        if path.is_file():
            return {"token": token, "file_path": str(path)}

    return None


def get_stream_entry(token, catalog_path=None):
    """Fetch the catalog metadata entry for a stream token if present."""
    if not token:
        return None

    for entry in read_stream_entries(catalog_path=catalog_path):
        if str(entry.get("token", "")) == str(token):
            return entry
    return None
