import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import safe_repo.core.media_links as media_links
from safe_repo.core.media_links import (
    add_youtube_catalog_entry,
    add_telegram_stream_entry,
    save_stream_file,
    append_stream_link,
    cleanup_old_stream_files,
    find_stream_entry_by_content_hash,
    get_public_base_url,
    get_stream_thumbnail_path,
    get_stream_storage_status,
    is_public_base_url_configured,
    is_stream_link_expired,
    read_stream_entries,
    StreamStorageLimitError,
)


def test_save_stream_file_creates_public_stream_and_player_urls(tmp_path):
    source = tmp_path / "sample.mp4"
    source.write_bytes(b"test-media")

    cache_dir = tmp_path / "cache"
    result = save_stream_file(
        str(source),
        base_url="https://example.com",
        cache_dir=str(cache_dir),
    )

    assert result is not None
    assert result["token"]
    assert result["stream_url"].startswith("https://example.com/stream/")
    assert result["player_url"].startswith("https://example.com/player/")
    assert os.path.exists(result["file_path"])
    assert os.path.getsize(result["file_path"]) == len(b"test-media")


def test_save_stream_file_persists_video_thumbnail(tmp_path, monkeypatch):
    source = tmp_path / "sample.mp4"
    source.write_bytes(b"test-media")
    cache_dir = tmp_path / "cache"
    monkeypatch.setattr(media_links.shutil, "which", lambda _name: "/usr/bin/ffmpeg")

    def fake_ffmpeg(command, **_kwargs):
        Path(command[-1]).write_bytes(b"jpeg")

    monkeypatch.setattr(media_links.subprocess, "run", fake_ffmpeg)
    result = save_stream_file(
        str(source),
        base_url="https://example.com",
        cache_dir=str(cache_dir),
    )

    assert result is not None
    assert result["thumbnail_url"] == f"https://example.com/thumbnail/{result['token']}"
    thumbnail_path = get_stream_thumbnail_path(result["token"])
    assert thumbnail_path is not None
    assert Path(thumbnail_path).read_bytes() == b"jpeg"


def test_save_stream_file_rejects_large_files(tmp_path):
    source = tmp_path / "large.mp4"
    source.write_bytes(b"x" * 1024)

    cache_dir = tmp_path / "cache"
    result = save_stream_file(
        str(source),
        base_url="https://example.com",
        cache_dir=str(cache_dir),
        max_size_mb=0,
    )

    assert result is None


def test_save_stream_file_enforces_persistent_volume_limit(tmp_path, monkeypatch):
    data_dir = tmp_path / "persistent"
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "existing.mp4").write_bytes(b"x" * (1024 * 1024))
    source = tmp_path / "new.mp4"
    source.write_bytes(b"new")
    monkeypatch.setenv("STREAM_DATA_DIR", str(data_dir))
    monkeypatch.setenv("STREAM_STORAGE_LIMIT_MB", "1")
    monkeypatch.delenv("STREAM_CACHE_DIR", raising=False)

    try:
        save_stream_file(str(source))
    except StreamStorageLimitError as error:
        assert "Persistent storage limit reached" in str(error)
    else:
        raise AssertionError("Expected the configured persistent-storage limit to reject the file")


def test_save_stream_file_evicts_oldest_cache_file_to_stay_within_limit(
    tmp_path, monkeypatch
):
    data_dir = tmp_path / "persistent"
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True)
    old_file = uploads_dir / ("a" * 32 + "_old.mp4")
    old_file.write_bytes(b"x" * (600 * 1024))
    source = tmp_path / "new.mp4"
    source.write_bytes(b"y" * (600 * 1024))
    monkeypatch.setenv("STREAM_DATA_DIR", str(data_dir))
    monkeypatch.setenv("STREAM_STORAGE_LIMIT_MB", "1")
    monkeypatch.delenv("STREAM_CACHE_DIR", raising=False)

    result = save_stream_file(str(source))

    assert result is not None
    assert not old_file.exists()
    assert get_stream_storage_status()["used_mb"] < 1


def test_daily_cleanup_removes_two_oldest_cached_videos(tmp_path, monkeypatch):
    data_dir = tmp_path / "persistent"
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True)
    files = [
        uploads_dir / f"{letter * 32}_video.mp4"
        for letter in ("a", "b", "c")
    ]
    for index, path in enumerate(files):
        path.write_bytes(b"video")
        os.utime(path, (index + 1, index + 1))
    monkeypatch.setenv("STREAM_DATA_DIR", str(data_dir))
    monkeypatch.setenv("STREAM_DAILY_CLEANUP_COUNT", "2")

    removed = cleanup_old_stream_files()

    assert removed == 2
    assert not files[0].exists()
    assert not files[1].exists()
    assert files[2].exists()


def test_storage_status_reports_usage_and_warning(tmp_path, monkeypatch):
    data_dir = tmp_path / "persistent"
    uploads_dir = data_dir / "uploads"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "large.mp4").write_bytes(b"x" * (512 * 1024))
    monkeypatch.setenv("STREAM_DATA_DIR", str(data_dir))
    monkeypatch.setenv("STREAM_STORAGE_LIMIT_MB", "1")
    monkeypatch.setenv("STREAM_STORAGE_WARNING_PERCENT", "50")

    status = get_stream_storage_status()

    assert status["used_mb"] == 0.5
    assert status["limit_mb"] == 1
    assert status["usage_percent"] == 50
    assert status["warning"] is True
    assert status["uploads_dir"] == str(uploads_dir)


def test_append_stream_link_stores_catalog_entry(tmp_path):
    archive_path = tmp_path / "links.txt"
    entry_path = tmp_path / "catalog.json"
    result = append_stream_link(
        "https://example.com/player/demo",
        "https://example.com/stream/demo",
        archive_path=str(archive_path),
        catalog_path=str(entry_path),
        subject="Movie",
        description="A sample description",
        title="Sample title",
        token="demo",
        thumbnail_url="https://example.com/thumb.jpg",
    )

    assert archive_path.exists()
    assert entry_path.exists()
    entries = read_stream_entries(catalog_path=str(entry_path))
    assert len(entries) == 1
    assert entries[0]["subject"] == "Movie"
    assert entries[0]["token"] == "demo"
    assert entries[0]["thumbnail_url"] == "https://example.com/thumb.jpg"
    assert entries[0]["status"] == "approved"


def test_append_stream_link_deduplicates_player_urls(tmp_path):
    catalog_path = tmp_path / "catalog.json"
    archive_path = tmp_path / "links.txt"
    append_stream_link(
        "https://example.com/player/same",
        "https://example.com/stream/first",
        archive_path=str(archive_path),
        catalog_path=str(catalog_path),
        token="first",
    )
    append_stream_link(
        "https://example.com/player/same",
        "https://example.com/stream/second",
        archive_path=str(archive_path),
        catalog_path=str(catalog_path),
        token="second",
    )

    entries = read_stream_entries(catalog_path=str(catalog_path))
    assert len(entries) == 1
    assert entries[0]["token"] == "first"


def test_stream_data_dir_migrates_existing_files_and_keeps_target_files(tmp_path, monkeypatch):
    legacy_repo = tmp_path / "legacy" / "mongo"
    legacy_repo.mkdir(parents=True)
    legacy_repo.joinpath("stream_links.txt").write_text("legacy links", encoding="utf-8")
    legacy_repo.joinpath("stream_catalog.json").write_text('[{"token":"old"}]', encoding="utf-8")
    legacy_cache = tmp_path / "legacy" / "core" / "stream_cache"
    legacy_cache.mkdir(parents=True)
    legacy_cache.joinpath("old_video.mp4").write_bytes(b"old media")
    monkeypatch.setattr(
        "safe_repo.core.media_links._get_shared_repo_dir",
        lambda: legacy_repo,
    )
    monkeypatch.setattr(
        "safe_repo.core.media_links.__file__",
        str(tmp_path / "legacy" / "core" / "media_links.py"),
    )
    data_dir = tmp_path / "persistent"
    data_dir.mkdir()
    existing_volume_cache = data_dir / "stream_cache"
    existing_volume_cache.mkdir()
    existing_volume_cache.joinpath("already_on_volume.mp4").write_bytes(b"existing volume media")
    catalog_target = data_dir / "stream_catalog.json"
    catalog_target.write_text('[{"token":"new"}]', encoding="utf-8")
    monkeypatch.setenv("STREAM_DATA_DIR", str(data_dir))
    monkeypatch.delenv("STREAM_LINKS_FILE", raising=False)
    monkeypatch.delenv("STREAM_CATALOG_FILE", raising=False)
    monkeypatch.delenv("STREAM_CACHE_DIR", raising=False)
    monkeypatch.setattr("safe_repo.core.media_links._STREAM_CACHE_DIR", None)

    assert read_stream_entries() == [{"token": "new"}]
    assert catalog_target.read_text(encoding="utf-8") == '[{"token":"new"}]'
    catalog_target.unlink()
    assert Path(media_links.get_catalog_path()).read_text(encoding="utf-8") == '[{"token":"old"}]'
    assert legacy_repo.joinpath("stream_catalog.json").exists()
    assert Path(media_links.get_archive_path()).read_text(encoding="utf-8") == "legacy links"
    assert media_links._get_cache_dir() == str(data_dir / "uploads")
    assert (data_dir / "uploads" / "old_video.mp4").read_bytes() == b"old media"
    assert (data_dir / "uploads" / "already_on_volume.mp4").read_bytes() == b"existing volume media"
    assert (data_dir / "stream_cache" / "already_on_volume.mp4").read_bytes() == b"existing volume media"
    assert (data_dir / "uploads" / "already_on_volume.mp4").stat().st_ino == (
        data_dir / "stream_cache" / "already_on_volume.mp4"
    ).stat().st_ino


def test_find_stream_entry_by_content_hash(tmp_path):
    catalog_path = tmp_path / "catalog.json"
    append_stream_link(
        "https://example.com/player/demo",
        "https://example.com/stream/demo",
        archive_path=str(tmp_path / "links.txt"),
        catalog_path=str(catalog_path),
        content_hash="telegram:file-id",
    )

    entry = find_stream_entry_by_content_hash(
        "telegram:file-id",
        catalog_path=str(catalog_path),
    )

    assert entry is not None
    assert entry["player_url"] == "https://example.com/player/demo"
    assert find_stream_entry_by_content_hash("missing", catalog_path=str(catalog_path)) is None


def test_public_base_url_detection(monkeypatch):
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    monkeypatch.delenv("RAILWAY_PUBLIC_DOMAIN", raising=False)
    monkeypatch.delenv("RAILWAY_STATIC_URL", raising=False)
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.delenv("BASE_URL", raising=False)
    monkeypatch.delenv("WEBSITE_URL", raising=False)

    assert get_public_base_url() == (
        "https://radheyojha9.up.railway.app"
    )
    assert is_public_base_url_configured() is True

    monkeypatch.setenv("PUBLIC_BASE_URL", "   ")
    monkeypatch.setenv("WEBSITE_URL", "https://study.example/")
    assert get_public_base_url() == "https://study.example"

    monkeypatch.setenv("PUBLIC_BASE_URL", "https://media.example")
    assert is_public_base_url_configured() is True


def test_public_base_url_skips_local_override_for_railway_domain(monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://127.0.0.1:8080")
    monkeypatch.setenv(
        "RAILWAY_PUBLIC_DOMAIN",
        "website-and-save-production-6cc96e47.up.railway.app",
    )

    assert (
        get_public_base_url()
        == "https://website-and-save-production-6cc96e47.up.railway.app"
    )
    assert is_public_base_url_configured() is True


def test_public_base_url_uses_railway_website_url_without_a_port(monkeypatch):
    for name in (
        "PUBLIC_BASE_URL",
        "RAILWAY_PUBLIC_DOMAIN",
        "RAILWAY_STATIC_URL",
        "RENDER_EXTERNAL_URL",
        "APP_URL",
        "BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(
        "WEBSITE_URL",
        "https://website-and-save-production-a359f624.up.railway.app",
    )

    assert (
        get_public_base_url()
        == "https://website-and-save-production-a359f624.up.railway.app"
    )


def test_public_base_url_normalizes_railway_port(monkeypatch):
    monkeypatch.setenv(
        "PUBLIC_BASE_URL",
        "https://radheyojha9.up.railway.app:8080",
    )

    assert get_public_base_url() == "https://radheyojha9.up.railway.app"
    assert is_public_base_url_configured() is True


def test_telegram_stream_entry_creates_website_player_and_deduplicates(tmp_path):
    catalog_path = tmp_path / "catalog.json"
    first = add_telegram_stream_entry(
        "https://t.me/streamchannel/2764?embed=1",
        "Large video",
        description="Large public video",
        subject="Science",
        category="Class 10",
        folder="Physics",
        content_hash="telegram:file-unique-id",
        base_url="https://example.com",
        catalog_path=str(catalog_path),
    )
    duplicate = add_telegram_stream_entry(
        "https://t.me/streamchannel/9999?embed=1",
        "Same large video",
        content_hash="telegram:file-unique-id",
        base_url="https://example.com",
        catalog_path=str(catalog_path),
    )

    assert first["player_url"].startswith("https://example.com/study/watch/tg-")
    assert first["added"] is True
    assert duplicate["duplicate"] is True
    assert duplicate["player_url"] == first["player_url"]
    entries = read_stream_entries(catalog_path=str(catalog_path))
    assert len(entries) == 1
    assert entries[0]["source"] == "telegram"
    assert entries[0]["telegram_url"] == "https://t.me/streamchannel/2764?embed=1"
    assert entries[0]["status"] == "approved"
    assert entries[0]["folder"] == "Physics"


def test_generated_stream_link_expires_after_24_hours(tmp_path):
    catalog_path = tmp_path / "catalog.json"
    append_stream_link(
        "https://radheyojha9.up.railway.app/player/abc",
        "https://radheyojha9.up.railway.app/stream/abc",
        token="abc",
        catalog_path=str(catalog_path),
    )
    entry = read_stream_entries(catalog_path=str(catalog_path))[0]
    expires_at = datetime.fromisoformat(entry["expires_at"])
    created_at = datetime.fromisoformat(entry["timestamp"]).replace(tzinfo=timezone.utc)
    validity = expires_at - created_at
    assert timedelta(hours=23, minutes=59) < validity < timedelta(hours=24, minutes=1)
    assert not is_stream_link_expired(entry)
    assert is_stream_link_expired(
        {"expires_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()}
    )


def test_add_youtube_catalog_entry_is_public_and_idempotent(tmp_path):
    catalog_path = tmp_path / "catalog.json"

    first = add_youtube_catalog_entry(
        "abcdefghijk",
        "Study lesson",
        "Teacher",
        base_url="https://study.example",
        catalog_path=str(catalog_path),
    )
    second = add_youtube_catalog_entry(
        "abcdefghijk",
        "Changed title",
        "Different channel",
        base_url="https://study.example",
        catalog_path=str(catalog_path),
    )

    entries = read_stream_entries(catalog_path=str(catalog_path))
    assert first["added"] is True
    assert second["added"] is False
    assert len(entries) == 1
    assert entries[0]["source"] == "youtube"
    assert entries[0]["youtube_video_id"] == "abcdefghijk"
    assert entries[0]["description"].startswith("Folder: YouTube")
    assert entries[0]["player_url"] == "https://study.example/study/watch/yt-abcdefghijk"
    assert entries[0]["status"] == "approved"


def test_add_youtube_catalog_entry_does_not_overwrite_invalid_catalog(tmp_path):
    catalog_path = tmp_path / "catalog.json"
    catalog_path.write_text("{invalid", encoding="utf-8")

    try:
        add_youtube_catalog_entry(
            "abcdefghijk",
            "Study lesson",
            "Teacher",
            catalog_path=str(catalog_path),
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid catalog content must not be overwritten")

    assert catalog_path.read_text(encoding="utf-8") == "{invalid"
