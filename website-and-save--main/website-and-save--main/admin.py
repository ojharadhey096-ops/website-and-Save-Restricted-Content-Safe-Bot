import hmac
import os
import secrets
from typing import Any, Dict, List, Optional

from flask import abort, redirect, render_template_string, request, session

from media_links import (
    get_stream_storage_status,
    read_stream_entries,
    update_stream_entries,
)
from study import load_catalog_entries

APPROVAL_STATUSES = {"pending", "approved", "rejected"}


def _load_entries(catalog_path: Optional[str] = None) -> List[Dict[str, Any]]:
    return read_stream_entries(catalog_path)


def is_admin() -> bool:
    return bool(session.get("is_admin"))


def require_admin():
    if not is_admin():
        abort(403)


def _csrf_token() -> str:
    token = session.get("admin_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["admin_csrf_token"] = token
    return token


def _require_admin_post():
    require_admin()
    expected = session.get("admin_csrf_token", "")
    supplied = request.form.get("csrf_token", "")
    if not expected or not supplied or not hmac.compare_digest(expected, supplied):
        abort(400, description="Invalid or missing admin form token.")


def admin_login_view():
    expected_username = os.environ.get("STUDY_ADMIN_USERNAME", "").strip()
    expected_password = os.environ.get("STUDY_ADMIN_PASSWORD", "")
    secret_key = os.environ.get("FLASK_SECRET_KEY", "").strip()
    if not expected_username or not expected_password or not secret_key:
        return render_template_string(
            _LOGIN_TEMPLATE,
            error=(
                "Admin login is not configured. Set STUDY_ADMIN_USERNAME, "
                "STUDY_ADMIN_PASSWORD, and FLASK_SECRET_KEY in the Railway "
                "service running this website, then redeploy."
            ),
        )

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if (
            hmac.compare_digest(username.encode("utf-8"), expected_username.encode("utf-8"))
            and hmac.compare_digest(password.encode("utf-8"), expected_password.encode("utf-8"))
        ):
            session.clear()
            session["is_admin"] = True
            return redirect("/admin/dashboard")
        return render_template_string(_LOGIN_TEMPLATE, error="Login details did not match.")
    return render_template_string(_LOGIN_TEMPLATE, error="")


_LOGIN_TEMPLATE = """
<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StudyHub Admin</title>
<style>
  *{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;
  color:#eaf1ff;background:radial-gradient(ellipse at top,#19345c,#080e1a 65%);font:15px/1.5 system-ui,sans-serif}
  main{width:min(100%,420px);padding:30px;border:1px solid #263a59;border-radius:22px;background:#101a2beF;
  box-shadow:0 24px 70px #0008}h1{margin:0 0 6px;font-size:26px}.muted{color:#9eafca}
  label{display:block;margin:18px 0 6px}input,button{width:100%;padding:12px 14px;border:1px solid #304463;border-radius:10px;
  color:inherit;background:#0b1423;font:inherit}button{margin-top:22px;border:0;background:#7cdebd;color:#082018;font-weight:750;cursor:pointer}
  .error{color:#ff9b9b}
</style>
<main><h1>StudyHub Admin</h1><p class="muted">Sign in to review and publish new videos.</p>
{% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
<form method="post"><label for="username">Username</label><input id="username" name="username" autocomplete="username" required>
<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">Sign in</button></form></main></html>
"""


def admin_dashboard_view():
    require_admin()
    entries = _load_entries()
    entries.sort(key=lambda item: str(item.get("timestamp") or ""), reverse=True)
    normalized = {
        entry["token"]: entry
        for entry in load_catalog_entries()
        if entry.get("token")
    }
    for entry in entries:
        normalized_entry = normalized.get(str(entry.get("token") or ""), {})
        entry.setdefault("folder", normalized_entry.get("folder") or "General")
    folders = sorted({str(entry.get("folder") or "General") for entry in entries})
    categories = sorted({str(entry.get("category") or "General") for entry in entries})
    for entry in entries:
        entry.setdefault("status", "approved")
        entry.setdefault("title", "Untitled")
        entry.setdefault("category", "General")
        entry.setdefault("folder", "General")
    return render_template_string(
        _DASHBOARD_TEMPLATE,
        entries=entries,
        folders=folders,
        categories=categories,
        csrf_token=_csrf_token(),
        pending_count=sum(entry["status"] == "pending" for entry in entries),
        storage=get_stream_storage_status(),
    )


_DASHBOARD_TEMPLATE = """
<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>StudyHub · Review queue</title>
<style>
  *{box-sizing:border-box}body{margin:0;color:#eaf1ff;background:#080e1a;font:14px/1.5 system-ui,sans-serif}
  a{color:#91d9ff;text-decoration:none}a:hover{text-decoration:underline}.shell{max-width:1280px;margin:auto;padding:26px 18px 60px}
  header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}
  h1{margin:0;font-size:clamp(24px,4vw,36px)}.muted{color:#9eafca}.count{margin:10px 0 22px}
  .entry{margin:14px 0;padding:18px;border:1px solid #223653;border-radius:18px;background:linear-gradient(145deg,#111d30,#0d1625)}
  .entry-head{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:12px}
  .badge{padding:4px 10px;border-radius:999px;background:#26344d;text-transform:capitalize}.pending{color:#ffd27c}.approved{color:#7ee2b6}.rejected{color:#ff9b9b}
  .meta{margin:6px 0 14px;overflow-wrap:anywhere}.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}
  label{display:grid;gap:5px;color:#b9c8df}input,textarea,select,button{width:100%;min-height:42px;padding:9px 11px;border:1px solid #304463;border-radius:9px;color:inherit;background:#0a1321;font:inherit}
  textarea{min-height:72px;resize:vertical}.buttons{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}.buttons button,.buttons a{width:auto;min-height:40px;padding:8px 13px;border:0;border-radius:9px;background:#79dfbd;color:#071b17;font-weight:700;cursor:pointer}
  .check{display:flex;align-items:center;gap:9px}.check input{width:18px;min-height:18px;accent-color:#79dfbd}
  .danger{background:#612d3a;color:#ffe5ea}.buttons .secondary{background:#25344b;color:#eaf1ff}
  .delete-form{margin-top:10px}.delete-form button{width:auto}
  .empty{padding:30px;text-align:center;border:1px dashed #304463;border-radius:16px;color:#9eafca}
  .storage{margin:0 0 18px;padding:14px 16px;border:1px solid #304463;border-radius:12px;background:#101a2b}
  .storage.warning{border-color:#9c7131;background:#332714;color:#ffe0a2}.storage-bar{height:8px;margin-top:8px;
  overflow:hidden;border-radius:99px;background:#26344b}.storage-bar span{display:block;height:100%;background:#79dfbd}
  .storage.warning .storage-bar span{background:#ffbf59}
  @media(max-width:600px){.shell{padding:18px 12px 42px}.entry{padding:14px}}
</style>
<main class="shell">
  <header><div><h1>Review queue</h1><div class="muted">Manage generated links before they reach the public library.</div></div><a href="/admin/logout">Sign out</a></header>
  <div class="count"><span class="badge pending">{{ pending_count }} pending</span><span class="muted"> · {{ entries|length }} total links</span></div>
  <section class="storage{% if storage.warning %} warning{% endif %}" aria-label="Persistent storage usage">
    <strong>Storage: {{ storage.used_mb }} MB / {{ storage.limit_mb }} MB ({{ storage.usage_percent }}%)</strong>
    {% if storage.warning %}<div role="alert">Warning: storage is nearly full. Remove unused media or increase the configured storage limit.</div>{% endif %}
    <div class="storage-bar" aria-hidden="true"><span style="width:{{ [storage.usage_percent, 100]|min }}%"></span></div>
  </section>
  {% if entries %}
    {% for entry in entries %}
      <article class="entry">
        <div class="entry-head"><strong>{{ entry.title or 'Untitled' }}</strong><span class="badge {{ entry.status }}">{{ entry.status }}</span></div>
        <div class="meta muted">
          Generated: {{ entry.timestamp or entry.date or 'Unknown' }} ·
          Category: {{ entry.category or 'General' }} · Folder: {{ entry.folder or 'General' }}<br>
          URL: {{ entry.player_url or entry.youtube_url or entry.telegram_url or entry.stream_url or 'Not available' }}
        </div>
        <form method="post" action="/admin/update/{{ entry.token }}">
          <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
          <div class="fields">
            <label>Title<input name="title" maxlength="300" value="{{ entry.title or '' }}" required></label>
            <label>Subject<input name="subject" maxlength="100" value="{{ entry.subject or 'General' }}" required></label>
            <label>Category<input name="category" maxlength="100" list="category-list" value="{{ entry.category or 'General' }}" required></label>
            <label>Folder<input name="folder" maxlength="100" list="folder-list" value="{{ entry.folder or 'General' }}" required></label>
            <label>Publication status<select name="status">
              {% for status in ('pending','approved','rejected') %}
                <option value="{{ status }}" {% if entry.status == status %}selected{% endif %}>{{ status|capitalize }}</option>
              {% endfor %}
            </select></label>
            <label class="check">Featured<input type="checkbox" name="featured" value="1" {% if entry.featured %}checked{% endif %}></label>
            <label class="check">Trending<input type="checkbox" name="trending" value="1" {% if entry.trending %}checked{% endif %}></label>
            <label style="grid-column:1/-1">Description<textarea name="description" maxlength="2000">{{ entry.description or '' }}</textarea></label>
          </div>
          <div class="buttons">
            <button type="submit">Save changes</button>
            <a class="secondary" href="/admin/preview/{{ entry.token }}" target="_blank" rel="noopener">Preview</a>
          </div>
        </form>
        <form class="delete-form" method="post" action="/admin/delete/{{ entry.token }}" onsubmit="return confirm('Delete this link?')">
          <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
          <button class="danger" type="submit">Delete</button>
        </form>
      </article>
    {% endfor %}
  {% else %}<div class="empty">No generated links yet.</div>{% endif %}
  <datalist id="folder-list">{% for folder in folders %}<option value="{{ folder }}">{% endfor %}</datalist>
  <datalist id="category-list">{% for category in categories %}<option value="{{ category }}">{% endfor %}</datalist>
</main></html>
"""


def admin_update_entry_view(token):
    _require_admin_post()
    status = (request.form.get("status") or "pending").strip().lower()
    if status not in APPROVAL_STATUSES:
        abort(400, description="Unknown publication status.")

    def update(entries):
        entry = next((item for item in entries if str(item.get("token")) == str(token)), None)
        if entry is None:
            abort(404)
        entry["title"] = (request.form.get("title") or "").strip()[:300] or "Untitled"
        entry["description"] = (request.form.get("description") or "").strip()[:2000]
        entry["subject"] = (request.form.get("subject") or "General").strip()[:100] or "General"
        entry["category"] = (request.form.get("category") or "General").strip()[:100] or "General"
        entry["folder"] = (request.form.get("folder") or "General").strip()[:100] or "General"
        entry["status"] = status
        entry["featured"] = request.form.get("featured") == "1"
        entry["trending"] = request.form.get("trending") == "1"

    update_stream_entries(update)
    return redirect("/admin/dashboard")


def admin_logout_view():
    session.clear()
    return redirect("/admin/login")


def toggle_featured_view(token):
    _require_admin_post()

    def update(entries):
        for entry in entries:
            if str(entry.get("token")) == str(token):
                entry["featured"] = not bool(entry.get("featured"))
                break

    update_stream_entries(update)
    return redirect("/admin/dashboard")


def toggle_trending_view(token):
    _require_admin_post()

    def update(entries):
        for entry in entries:
            if str(entry.get("token")) == str(token):
                entry["trending"] = not bool(entry.get("trending"))
                break

    update_stream_entries(update)
    return redirect("/admin/dashboard")


def delete_entry_view(token):
    _require_admin_post()

    def update(entries):
        entries[:] = [entry for entry in entries if str(entry.get("token")) != str(token)]

    update_stream_entries(update)
    return redirect("/admin/dashboard")


def admin_preview_view(token):
    require_admin()
    entries = _load_entries()
    entry = next((item for item in entries if str(item.get("token")) == str(token)), None)
    if entry is None:
        abort(404)
    if entry.get("source") in {"youtube", "telegram"}:
        return redirect(f"/study/watch/{token}")
    return redirect(f"/player/{token}")
