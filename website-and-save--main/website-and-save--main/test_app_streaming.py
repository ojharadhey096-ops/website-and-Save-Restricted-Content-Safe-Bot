import json
import os
import re
import threading

import app as app_module
from app import app, build_stream_response


def test_bot_lock_allows_only_one_concurrent_launcher(tmp_path):
    lock_file = str(tmp_path / "safe_repo_bot.lock")
    thread_count = 8
    barrier = threading.Barrier(thread_count)
    acquired = []

    def attempt_lock():
        barrier.wait()
        acquired.append(app_module._acquire_bot_lock(lock_file))

    threads = [
        threading.Thread(target=attempt_lock)
        for _ in range(thread_count)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    lock_fds = [fd for fd in acquired if fd is not None]
    assert len(lock_fds) == 1

    app_module._release_bot_lock(lock_fds[0])
    next_lock_fd = app_module._acquire_bot_lock(lock_file)
    assert next_lock_fd is not None
    app_module._release_bot_lock(next_lock_fd)


def test_build_stream_response_uses_inline_video_mimetype(tmp_path):
    media_path = tmp_path / "sample.mp4"
    media_path.write_bytes(b"fake mp4")

    with app.test_request_context('/'):
        response = build_stream_response(str(media_path), as_attachment=False)

    assert response.mimetype == "video/mp4"
    assert "inline" in response.headers.get("Content-Disposition", "")


def test_build_stream_response_uses_attachment_for_download(tmp_path):
    media_path = tmp_path / "sample.mp4"
    media_path.write_bytes(b"fake mp4")

    with app.test_request_context('/'):
        response = build_stream_response(str(media_path), as_attachment=True)

    assert response.mimetype == "video/mp4"
    assert "attachment" in response.headers.get("Content-Disposition", "")


def test_health_endpoint_tracks_bot_subprocess(monkeypatch):
    class RunningProcess:
        def poll(self):
            return None

    monkeypatch.setattr(app_module, "BOT_PROCESS", RunningProcess())
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "bot": "running"}

    class StoppedProcess:
        def poll(self):
            return 1

    monkeypatch.setattr(app_module, "BOT_PROCESS", StoppedProcess())
    response = app.test_client().get("/health")
    assert response.status_code == 503
    assert response.get_json()["status"] == "degraded"


def test_stream_thumbnail_route_serves_catalog_thumbnail(tmp_path, monkeypatch):
    thumbnail = tmp_path / "thumb.jpg"
    thumbnail.write_bytes(b"jpeg")
    monkeypatch.setattr(
        app_module,
        "get_stream_thumbnail_path",
        lambda _token: str(thumbnail),
    )

    response = app.test_client().get("/thumbnail/video-token")

    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"
    assert response.data == b"jpeg"


def test_homepage_uses_hindi_labels_and_responsive_devanagari_font():
    client = app.test_client()
    response = client.get("/")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert '<html lang="hi">' in page
    assert "आपकी डिजिटल पाठशाला" in page
    assert "🔎 खोजें" in page
    assert "showModal()" in page
    assert '<dialog id="admin-login-dialog"' in page
    assert 'action="/admin/login" method="post"' in page
    assert 'name="username"' in page and 'name="password"' in page
    assert "Math.random() * ambientPalettes.length" in page
    assert "hsla(var(--ambient-hue)" in page
    assert "filter:blur(92px)" in page

    study_page = client.get("/study")
    assert study_page.status_code == 200
    study_html = study_page.get_data(as_text=True)
    assert "आपकी अध्ययन सामग्री" in study_html
    assert "showModal()" in study_html
    assert '<dialog id="admin-login-dialog"' in study_html
    assert "Math.random() * ambientPalettes.length" in study_html
    assert "hsla(var(--ambient-hue)" in study_html
    assert "filter:blur(92px)" in study_html


def test_study_page_shows_thumbnail_cards_and_fallbacks(monkeypatch):
    thumbnail_video = {
        "token": "thumb",
        "title": "Physics lesson",
        "subject": "Physics",
        "category": "Class 11",
        "folder": "Mechanics",
        "description": "Motion and force lesson",
        "thumbnail_url": "https://images.example/physics.jpg",
        "watch_url": "/study/watch/thumb",
    }
    fallback_video = {
        "token": "fallback",
        "title": "Chemistry lesson",
        "subject": "Chemistry",
        "category": "Class 12",
        "folder": "Atoms",
        "description": "Atomic structure lesson",
        "thumbnail_url": "",
        "watch_url": "/study/watch/fallback",
    }
    monkeypatch.setattr(
        app_module,
        "build_video_index",
        lambda **_kwargs: {
            "videos": [thumbnail_video, fallback_video],
            "featured": [thumbnail_video],
            "latest": [thumbnail_video],
            "trending": [fallback_video],
            "subjects": [],
            "categories": [],
            "folders": [{"name": "Mechanics", "count": 1}],
            "playlists": [],
            "filter_summary": {},
        },
    )

    response = app.test_client().get("/study")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert 'src="https://images.example/physics.jpg"' in page
    assert 'alt="" loading="lazy" decoding="async"' in page
    assert "Ch" in page
    assert "Motion and force lesson" in page
    assert "Atomic structure lesson" in page
    assert 'href="/study/watch/thumb"' in page
    assert 'href="/study/watch/fallback"' in page
    assert 'href="/study?folder=Mechanics"' in page
    assert "No folders yet" not in page
    assert "खास वीडियो" not in page
    assert "लोकप्रिय वीडियो" not in page


def test_admin_login_requires_explicit_credentials(monkeypatch):
    monkeypatch.delenv("STUDY_ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("STUDY_ADMIN_PASSWORD", raising=False)
    monkeypatch.delenv("FLASK_SECRET_KEY", raising=False)

    client = app.test_client()
    response = client.post(
        "/admin/login",
        data={"username": "admin", "password": "admin123"},
    )

    assert response.status_code == 200
    assert b"Admin login is not configured" in response.data
    with client.session_transaction() as admin_session:
        assert not admin_session.get("is_admin")


def test_admin_login_accepts_configured_credentials(monkeypatch):
    monkeypatch.setenv("STUDY_ADMIN_USERNAME", "site-admin")
    monkeypatch.setenv("STUDY_ADMIN_PASSWORD", "long-random-test-password")
    monkeypatch.setenv("FLASK_SECRET_KEY", "persistent-test-secret-key")

    client = app.test_client()
    response = client.post(
        "/admin/login",
        data={"username": "site-admin", "password": "long-random-test-password"},
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/dashboard")
    with client.session_transaction() as admin_session:
        assert admin_session.get("is_admin") is True


def test_player_page_offers_1080p_and_extended_playback_controls(monkeypatch):
    token = "a" * 32
    monkeypatch.setattr(app_module, "get_stream_file", lambda _token: {"file_path": "/tmp/video.mp4"})
    monkeypatch.setattr(app_module, "get_public_base_url", lambda: "https://example.com")
    monkeypatch.setattr(app_module, "get_stream_entry", lambda _token: {"status": "pending"})

    response = app.test_client().get(f"/player/{token}")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert '<option value="1080p">1080p</option>' in page
    assert '<option value="4">4×</option>' in page
    assert 'id="loop"' in page
    assert 'id="rotate"' in page
    assert 'id="fit"' in page
    assert "seekbackward" in page
    assert "seekforward" in page
    assert "seekBy(-10)" in page
    assert "seekBy(10)" in page
    assert "setPositionState" in page
    assert "const canTranscode = true" in page
    assert "Trying a compatible version" in page
    assert "Made by Rk" in page


def test_expired_stream_link_returns_not_found(monkeypatch):
    token = "d" * 32
    monkeypatch.setattr(
        app_module,
        "get_stream_entry",
        lambda _token: {
            "status": "approved",
            "expires_at": "2000-01-01T00:00:00+00:00",
        },
    )

    response = app.test_client().get(f"/player/{token}")

    assert response.status_code == 404


def test_1080p_quality_endpoint_serves_variant(monkeypatch, tmp_path):
    token = "b" * 32
    variant = tmp_path / "1080p.mp4"
    variant.write_bytes(b"fake mp4")
    monkeypatch.setattr(app_module, "get_stream_file", lambda _token: {"file_path": "/tmp/video.mp4"})
    monkeypatch.setattr(app_module, "get_stream_entry", lambda _token: {"status": "approved"})
    monkeypatch.setattr(app_module, "build_quality_variant", lambda _path, _token, quality: str(variant) if quality == "1080p" else None)

    response = app.test_client().get(f"/stream/{token}/1080p")

    assert response.status_code == 200
    assert response.mimetype == "video/mp4"


def test_study_watch_page_registers_mobile_media_seek_controls(monkeypatch):
    token = "c" * 32
    video = {
        "token": token,
        "source": "stream",
        "title": "Study lesson",
        "subject": "Science",
        "category": "Class 10",
        "description": "A study video",
        "stream_url": f"/stream/{token}",
        "player_url": f"/player/{token}",
    }
    monkeypatch.setattr(app_module, "load_catalog_entries", lambda: [video])

    response = app.test_client().get(f"/study/watch/{token}")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "setStudyMediaAction('seekbackward', () => seekStudyVideo(-10))" in page
    assert "setStudyMediaAction('seekforward', () => seekStudyVideo(10))" in page
    assert "setPositionState" in page


def test_youtube_study_watch_page_embeds_original_youtube_video(monkeypatch):
    video = {
        "token": "yt-abcdefghijk",
        "source": "youtube",
        "youtube_video_id": "abcdefghijk",
        "youtube_url": "https://www.youtube.com/watch?v=abcdefghijk",
        "title": "Study lesson",
        "subject": "YouTube",
        "category": "YouTube",
        "description": "Folder: YouTube",
        "stream_url": "",
        "player_url": "https://example.com/study/watch/yt-abcdefghijk",
    }
    monkeypatch.setattr(app_module, "load_catalog_entries", lambda: [video])

    response = app.test_client().get("/study/watch/yt-abcdefghijk")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "https://www.youtube-nocookie.com/embed/abcdefghijk" in page
    assert "Open original on YouTube" in page
    assert "Open direct stream" not in page


def test_youtube_study_watch_page_rejects_invalid_embed_id(monkeypatch):
    monkeypatch.setattr(
        app_module,
        "load_catalog_entries",
        lambda: [{"token": "yt-invalid", "source": "youtube", "youtube_video_id": "bad"}],
    )

    response = app.test_client().get("/study/watch/yt-invalid")

    assert response.status_code == 404


def test_telegram_fallback_watch_page_embeds_media_on_website(monkeypatch):
    video = {
        "token": "tg-1234567890abcdef12345678",
        "source": "telegram",
        "telegram_url": "https://t.me/Link09660/2764?embed=1",
        "title": "Large video",
        "subject": "Science",
        "category": "Class 10",
        "description": "Large public video",
        "status": "pending",
        "stream_url": "",
        "player_url": "https://example.com/study/watch/tg-1234567890abcdef12345678",
    }
    monkeypatch.setattr(app_module, "load_catalog_entries", lambda: [video])

    response = app.test_client().get(f"/study/watch/{video['token']}")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "https://t.me/Link09660/2764?embed=1" in page
    assert "Open website player" in page


def test_telegram_watch_page_rejects_external_embed_url(monkeypatch):
    video = {
        "token": "tg-invalid",
        "source": "telegram",
        "telegram_url": "https://evil.example/stream/1?embed=1",
        "title": "Invalid video",
        "subject": "General",
        "category": "General",
    }
    monkeypatch.setattr(app_module, "load_catalog_entries", lambda: [video])

    response = app.test_client().get("/study/watch/tg-invalid")

    assert response.status_code == 404


def test_pending_link_is_public_and_admin_can_assign_folder(monkeypatch, tmp_path):
    token = "c" * 32
    catalog_path = tmp_path / "catalog.json"
    entry = {
        "token": token,
        "title": "Pending lesson",
        "description": "Review me",
        "subject": "General",
        "category": "General",
        "folder": "General",
        "status": "pending",
        "timestamp": "2026-12-16 03:00:00",
        "player_url": f"https://example.com/player/{token}",
        "stream_url": f"https://example.com/stream/{token}",
    }
    catalog_path.write_text(json.dumps([entry]), encoding="utf-8")
    media_path = tmp_path / "lesson.mp4"
    media_path.write_bytes(b"video")
    storage_dir = tmp_path / "persistent"
    uploads_dir = storage_dir / "uploads"
    uploads_dir.mkdir(parents=True)
    (uploads_dir / "large.mp4").write_bytes(b"x" * (900 * 1024))
    monkeypatch.setenv("STREAM_CATALOG_FILE", str(catalog_path))
    monkeypatch.setenv("STREAM_DATA_DIR", str(storage_dir))
    monkeypatch.setenv("STREAM_STORAGE_LIMIT_MB", "1")
    monkeypatch.setenv("STREAM_STORAGE_WARNING_PERCENT", "80")
    monkeypatch.setattr(
        app_module,
        "get_stream_file",
        lambda _token: {"file_path": str(media_path)},
    )
    client = app.test_client()

    public_study = client.get("/study").get_data(as_text=True)
    assert "Pending lesson" in public_study
    assert "Review me" in public_study
    assert client.get(f"/study/watch/{token}").status_code == 200
    assert client.get(f"/player/{token}").status_code == 200
    assert client.get(f"/stream/{token}").status_code == 200
    assert client.post(
        f"/admin/update/{token}",
        data={"status": "approved", "csrf_token": "invalid"},
    ).status_code == 403

    with client.session_transaction() as admin_session:
        admin_session["is_admin"] = True
    assert client.get(f"/admin/preview/{token}").status_code == 302
    assert client.get(f"/player/{token}").status_code == 200
    dashboard = client.get("/admin/dashboard")
    dashboard_html = dashboard.get_data(as_text=True)
    assert "Pending lesson" in dashboard_html
    assert "Publication status" not in dashboard_html
    assert "Warning: storage is nearly full" in dashboard_html
    csrf_token = re.search(
        r'name="csrf_token" value="([^"]+)"',
        dashboard_html,
    ).group(1)

    response = client.post(
        f"/admin/update/{token}",
        data={
            "csrf_token": csrf_token,
            "title": "Approved lesson",
            "subject": "Science",
            "category": "Biology",
            "folder": "Cells",
            "description": "Approved for study",
        },
    )

    assert response.status_code == 302
    persisted_entry = json.loads(catalog_path.read_text(encoding="utf-8"))[0]
    assert persisted_entry["status"] == "approved"
    assert persisted_entry["category"] == "Biology"
    assert persisted_entry["folder"] == "Cells"
    study_response = client.get("/study?folder=Cells")
    study_html = study_response.get_data(as_text=True)
    assert study_response.status_code == 200
    assert "Approved lesson" in study_html
    assert 'href="/study?folder=Cells"' in study_html
    assert client.get(f"/player/{token}").status_code == 200
