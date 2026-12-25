import os
import time
import threading
import fcntl
import mimetypes
import re
import shutil
import subprocess
import uuid
import secrets
import logging
from pathlib import Path
from urllib.parse import urlsplit
import requests
from flask import Flask, send_file, abort, redirect, request, render_template_string, jsonify
from safe_repo.core.media_links import (
  get_public_base_url,
  get_stream_file,
  get_stream_thumbnail_path,
  read_stream_entries,
  get_stream_entry,
  is_stream_link_expired,
  cleanup_old_stream_files,
)
from safe_repo.web.admin import (
    admin_dashboard_view,
    admin_login_view,
    admin_logout_view,
    admin_preview_view,
    admin_update_entry_view,
    delete_entry_view,
    is_admin,
    toggle_featured_view,
    toggle_trending_view,
)
from safe_repo.web.study import build_public_study_url, build_video_index, load_catalog_entries

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("FLASK_SECRET_KEY"):
    logging.warning("FLASK_SECRET_KEY is unset; admin sessions will not survive process restarts.")
QUALITY_HEIGHTS = {"360p": 360, "480p": 480, "720p": 720, "1080p": 1080}
_quality_lock = threading.Lock()

# Auto-ping settings
AUTO_PING_ENABLED = True
AUTO_PING_INTERVAL = 300  # 5 minutes in seconds
APP_URL = None
BOT_PROCESS = None
BOT_LAST_EXIT = None
BOT_SHUTDOWN = threading.Event()
BOT_LOCK_FILE = "/tmp/safe_repo_bot.lock"


def auto_ping():
    """Background task to keep the app awake by pinging itself periodically"""
    while AUTO_PING_ENABLED and APP_URL:
        try:
            response = requests.get(APP_URL, timeout=10)
            print(f"Auto-ping successful: {response.status_code}")
        except Exception as e:
            print(f"Auto-ping failed: {str(e)}")
        time.sleep(AUTO_PING_INTERVAL)


@app.route('/')
def home():
    subject_filter = (request.args.get('subject') or '').strip()
    date_filter = (request.args.get('date') or '').strip()
    search_query = (request.args.get('q') or '').strip()
    folder_filter = (request.args.get('folder') or '').strip()
    index = build_video_index(subject=subject_filter, date=date_filter, q=search_query, folder=folder_filter)
    videos = index.get("videos", [])
    featured = index.get("featured", [])
    latest = index.get("latest", [])
    trending = index.get("trending", [])
    subjects = index.get("subjects", [])
    playlists = index.get("playlists", [])
    filter_summary = index.get("filter_summary", {})

    return render_template_string("""
    <html lang="hi">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>StudyHub | आपकी डिजिटल पाठशाला</title>
        <meta name="description" content="विषय के अनुसार अध्ययन वीडियो खोजें और सुरक्षित रूप से देखें।">
        <style>
          :root { color-scheme: dark; --ambient-hue:225; --ambient-hue-alt:15; }
          body { position:relative; isolation:isolate; margin:0; font-family:Inter, "Noto Sans Devanagari", "Nirmala UI", system-ui, sans-serif; background:linear-gradient(135deg,#07101f,#0b1730 55%,#102342); color:#f8fafc; }
          body::before { content:""; position:fixed; z-index:-1; inset:-18%; pointer-events:none; background:radial-gradient(circle at 22% 28%,hsla(var(--ambient-hue),66%,62%,.32),transparent 30%),radial-gradient(circle at 78% 72%,hsla(var(--ambient-hue-alt),64%,64%,.25),transparent 32%); filter:blur(92px); opacity:.48; }
          .wrap { position:relative; z-index:1; max-width: 1280px; margin:0 auto; padding:24px; }
          .topbar { position:sticky; top:0; z-index:20; display:flex; justify-content:space-between; align-items:center; padding:12px 16px; margin:0 auto 16px; max-width:1280px; border-radius:999px; background:rgba(2,6,23,0.75); border:1px solid rgba(148,163,184,0.25); backdrop-filter:blur(12px); }
          .topbar a { color:white; text-decoration:none; margin-right:12px; font-weight:600; }
          .topbar .right { display:flex; align-items:center; flex-wrap:wrap; justify-content:flex-end; gap:10px; }
          .theme-toggle { border:none; border-radius:999px; padding:8px 10px; background:linear-gradient(135deg,#2563eb,#0ea5e9); color:white; cursor:pointer; }
          .admin-link { border:0; color:white; text-decoration:none; padding:8px 12px; border-radius:999px; background:#1d4ed8; font:inherit; font-weight:700; cursor:pointer; }
          dialog { width:min(420px,calc(100% - 28px)); padding:0; border:1px solid #3b5f96; border-radius:20px; color:#f8fafc; background:#0d1930; box-shadow:0 28px 90px #0009; }
          dialog::backdrop { background:#020617c9; backdrop-filter:blur(6px); }
          .admin-dialog-form { display:grid; gap:14px; padding:24px; }
          .admin-dialog-heading { display:flex; align-items:center; justify-content:space-between; gap:12px; }
          .admin-dialog-heading h2 { margin:0; font-size:1.35rem; }
          .admin-dialog-close { border:0; border-radius:9px; padding:7px 10px; background:#1d2c46; color:inherit; font-size:1.1rem; cursor:pointer; }
          .admin-dialog-form label { display:grid; gap:6px; color:#c8d7ee; font-weight:650; }
          .admin-dialog-form input { width:100%; min-height:44px; padding:10px 12px; border:1px solid #35527c; border-radius:10px; background:#071326; color:inherit; font:inherit; }
          .admin-dialog-submit { min-height:44px; border:0; border-radius:10px; background:#2563eb; color:white; font:inherit; font-weight:750; cursor:pointer; }
          .admin-dialog-note { margin:0; color:#9fb0c8; font-size:.86rem; }
          .hero { padding:32px; border-radius:24px; background:linear-gradient(135deg,#123b82,#1d4ed8 58%,#2563eb); box-shadow:0 20px 45px rgba(0,0,0,0.25); }
          .hero h1 { margin:0 0 8px; font-size:2rem; }
          .hero p { color:#e2e8f0; margin:0 0 16px; }
          .search-box { display:flex; gap:10px; flex-wrap:wrap; margin-top:14px; }
          .search-box input { flex:1; min-width:220px; padding:12px 14px; border-radius:999px; border:1px solid rgba(255,255,255,0.25); background:rgba(255,255,255,0.16); color:white; }
          .search-box button { padding:12px 16px; border-radius:999px; border:none; background:#fff; color:#0f172a; font-weight:700; }
          .stats { display:grid; gap:16px; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); margin-top:18px; }
          .card { background:rgba(13,25,46,0.92); border:1px solid rgba(96,165,250,0.2); border-radius:18px; padding:16px; backdrop-filter:blur(8px); }
          .pill { display:inline-block; background:linear-gradient(135deg,#2563eb,#0ea5e9); padding:6px 10px; border-radius:999px; font-size:0.8rem; margin-right:6px; margin-bottom:6px; font-weight:600; }
          .muted { color:#94a3b8; font-size:0.92rem; }
          .featured { display:grid; gap:14px; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); margin-top:16px; }
          .featured-card { padding:16px; background:linear-gradient(135deg,#10213c,#0d1930); border:1px solid rgba(96,165,250,0.2); border-radius:18px; }
          .thumb { height:136px; border-radius:14px; display:flex; align-items:center; justify-content:center; font-size:1.3rem; font-weight:700; color:white; margin-bottom:12px; background:linear-gradient(135deg,#1d4ed8,#38bdf8); overflow:hidden; }
          .thumb img { width:100%; height:100%; object-fit:cover; }
          .section { margin-top:24px; }
          .subject-banner { padding:16px 18px; border-radius:16px; background:linear-gradient(135deg,#10213c,#15315b); border:1px solid rgba(96,165,250,0.2); margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }
          .subject-banner a { color:#93c5fd; text-decoration:none; font-weight:600; }
          .video-grid { display:grid; gap:14px; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); }
          .video-item { display:flex; flex-direction:column; gap:10px; padding:14px; background:#0d1930; border:1px solid rgba(96,165,250,0.2); border-radius:14px; min-height:190px; }
          .featured-card,.video-item,.card { transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }
          .featured-card:hover,.video-item:hover { transform:translateY(-3px); border-color:#38bdf8; box-shadow:0 16px 36px rgba(2,132,199,.14); }
          .search-box input:focus { outline:2px solid #67e8f9; outline-offset:2px; }
          .search-box button,.actions a { transition:transform .18s ease,filter .18s ease; }
          .search-box button:hover,.actions a:hover { transform:translateY(-1px); filter:brightness(1.12); }
          @media(max-width:620px) { .wrap{padding:14px}.topbar{border-radius:18px;margin:0 10px 12px}.hero{padding:22px}.topbar .right{gap:4px}.topbar a{margin-right:6px} }
          .actions a { color:#93c5fd; text-decoration:none; margin-right:8px; }
          a { color:#93c5fd; }
          .theme-note { font-size:0.84rem; color:#cbd5e1; margin-top:6px; }
          body[data-theme="light"] { background:#f8fafc; color:#0f172a; }
          body[data-theme="light"]::before { opacity:.15; }
          body[data-theme="light"] .card,
          body[data-theme="light"] .featured-card,
          body[data-theme="light"] .video-item,
          body[data-theme="light"] .subject-banner,
          body[data-theme="light"] .hero { background:#ffffff; color:#0f172a; border-color:#dbeafe; }
          body[data-theme="light"] .muted { color:#475569; }
          body[data-theme="light"] .topbar { background:rgba(255,255,255,0.9); border-color:#dbeafe; }
          body[data-theme="light"] .topbar a { color:#0f172a; }
          body[data-theme="light"] .admin-link { color:white; }
          body[data-theme="light"] dialog { color:#122035; background:#fff; border-color:#c7d8f0; }
          body[data-theme="light"] .admin-dialog-form label { color:#334155; }
          body[data-theme="light"] .admin-dialog-form input { color:#122035; background:#f8fafc; border-color:#cbd5e1; }
          body[data-theme="light"] .admin-dialog-close { color:#122035; background:#e8eef8; }
        </style>
        <script>
          const ambientPalettes = [[210, 4], [198, 350], [222, 12], [190, 342]];
          const ambientPalette = ambientPalettes[Math.floor(Math.random() * ambientPalettes.length)];
          document.documentElement.style.setProperty("--ambient-hue", ambientPalette[0]);
          document.documentElement.style.setProperty("--ambient-hue-alt", ambientPalette[1]);
        </script>
      </head>
      <body>
        <div class="topbar">
          <div><strong>StudyHub</strong></div>
          <div class="right">
            <a href="/">होम</a>
            <a href="/study">अध्ययन</a>
            <button class="admin-link" type="button" onclick="document.getElementById('admin-login-dialog').showModal()">Admin Login</button>
            <button class="theme-toggle" type="button" aria-label="थीम बदलें" onclick="toggleTheme()">☀️</button>
          </div>
        </div>
        <dialog id="admin-login-dialog" aria-labelledby="admin-login-title">
          <form class="admin-dialog-form" action="/admin/login" method="post">
            <div class="admin-dialog-heading">
              <h2 id="admin-login-title">Admin Login</h2>
              <button class="admin-dialog-close" type="button" aria-label="Close login" onclick="document.getElementById('admin-login-dialog').close()">×</button>
            </div>
            <label for="admin-username">Username<input id="admin-username" name="username" autocomplete="username" required></label>
            <label for="admin-password">Password<input id="admin-password" name="password" type="password" autocomplete="current-password" required></label>
            <p class="admin-dialog-note">Use the credentials configured by the site owner.</p>
            <button class="admin-dialog-submit" type="submit">Sign in</button>
          </form>
        </dialog>
        <div class="wrap">
          <div class="hero">
            <h1>StudyHub — आपकी डिजिटल पाठशाला</h1>
            <p>स्वीकृत वीडियो, विषय के अनुसार प्लेलिस्ट और पढ़ाई के लिए आसान वीडियो प्लेयर।</p>
            {% if filter_summary.subject or filter_summary.date or filter_summary.q or filter_summary.folder %}
            <div class="theme-note" style="margin-bottom:10px;">फ़िल्टर किए गए परिणाम: {% if filter_summary.subject %}विषय={{ filter_summary.subject }}{% endif %}{% if filter_summary.folder %} · फ़ोल्डर={{ filter_summary.folder }}{% endif %}{% if filter_summary.date %} · तारीख={{ filter_summary.date }}{% endif %}{% if filter_summary.q %} · खोज={{ filter_summary.q }}{% endif %}</div>
            {% endif %}
            <form class="search-box" action="/" method="get" style="margin-top:14px;">
              <input type="text" name="q" value="{{ request.args.get('q','') }}" placeholder="पाठ, विषय या अध्याय खोजें" aria-label="खोज शब्द" />
              <input type="text" name="subject" value="{{ request.args.get('subject','') }}" placeholder="विषय" aria-label="विषय" />
              <input type="text" name="folder" value="{{ request.args.get('folder','') }}" placeholder="फ़ोल्डर" aria-label="फ़ोल्डर" />
              <input type="text" name="date" value="{{ request.args.get('date','') }}" placeholder="तारीख (YYYY-MM-DD)" aria-label="तारीख" />
              <button type="submit">🔎 खोजें</button>
              <a href="/" style="padding:12px 16px; border-radius:999px; border:none; background:rgba(255,255,255,0.14); color:white; text-decoration:none; font-weight:700;">साफ़ करें</a>
            </form>
            <div class="stats">
              <div class="card">
                <div><strong>{{ videos|length }}</strong></div>
                <div class="muted">उपलब्ध अध्ययन वीडियो</div>
              </div>
              <div class="card">
                <div><strong>{{ subjects|length }}</strong></div>
                <div class="muted">विषय श्रेणियाँ</div>
              </div>
              <div class="card">
                <div><strong>{{ featured|length }}</strong></div>
                <div class="muted">चुने हुए वीडियो</div>
              </div>
            </div>
          </div>

          <div class="section">
            <h2>⭐ खास वीडियो</h2>
            <div class="featured">
              {% if featured %}
                {% for item in featured %}
                  <div class="featured-card">
                    <div class="thumb">
                      {% if item.thumbnail_url %}<img src="{{ item.thumbnail_url }}" alt="" loading="lazy" />{% else %}{{ (item.subject or 'पढ़ाई')[:2] }}{% endif %}
                    </div>
                    <strong>{{ item.title }}</strong>
                    <div class="muted">{{ item.subject }} · {{ item.category }}</div>
                    <div class="theme-note">दोहराई और तेज़ पढ़ाई के लिए चुना गया।</div>
                    <div class="actions" style="margin-top:10px;">
                      <a href="{{ item.watch_url }}">▶️ देखें</a>
                      <a href="{{ item.player_url }}">वीडियो प्लेयर</a>
                    </div>
                  </div>
                {% endfor %}
              {% else %}
                <div class="card">अभी कोई खास वीडियो उपलब्ध नहीं है।</div>
              {% endif %}
            </div>
          </div>

          {% if playlists %}
            <div class="section">
              <h2>📚 विषय के अनुसार प्लेलिस्ट</h2>
              <div class="video-grid">
                {% for playlist in playlists %}
                  <div class="video-item">
                    <div class="thumb">{{ playlist.subject[:2].upper() }}</div>
                    <div>
                      <strong>{{ playlist.subject }}</strong>
                      <div class="muted">झटपट पढ़ाई के लिए {{ playlist.videos|length }} वीडियो</div>
                    </div>
                    <div class="actions">
                      <a href="/study?subject={{ playlist.subject|urlencode }}&folder={{ playlist.folder|urlencode }}">प्लेलिस्ट खोलें</a>
                    </div>
                  </div>
                {% endfor %}
              </div>
            </div>
          {% endif %}

          {% if subjects %}
            {% for subject in subjects %}
              {% set subject_videos = [] %}
              {% for item in videos if item.subject == subject.name %}
                {% set _ = subject_videos.append(item) %}
              {% endfor %}
              {% if subject_videos %}
                <div class="section">
                  <div class="subject-banner">
                    <div>
                      <h3 style="margin:0 0 6px;">{{ subject.name }}</h3>
                      <div class="muted">एकाग्र पढ़ाई के लिए {{ subject_videos|length }} वीडियो</div>
                    </div>
                    <a href="/study?subject={{ subject.name|urlencode }}">{{ subject.name }} के वीडियो देखें</a>
                  </div>
                  <div class="video-grid">
                    {% for item in subject_videos[:6] %}
                      <div class="video-item">
                        <div class="thumb">
                          {% if item.thumbnail_url %}<img src="{{ item.thumbnail_url }}" alt="" loading="lazy" />{% else %}{{ subject.name[:2] }}{% endif %}
                        </div>
                        <div>
                          <strong>{{ item.title }}</strong>
                          <div class="muted">{{ (item.description or 'Study video')[:120] }}{% if item.description and item.description|length > 120 %}...{% endif %}</div>
                        </div>
                        <div class="actions">
                          <a href="{{ item.watch_url }}">▶️ देखें</a>
                          <a href="{{ item.player_url }}">वीडियो प्लेयर</a>
                        </div>
                      </div>
                    {% endfor %}
                  </div>
                </div>
              {% endif %}
            {% endfor %}
          {% else %}
            <div class="section">
              <div class="card">अभी कोई स्वीकृत वीडियो नहीं है।</div>
            </div>
          {% endif %}
        </div>
        <script>
        const savedTheme = window.localStorage.getItem("studyhub-theme");
        if (savedTheme === "light" || savedTheme === "dark") {
          document.body.setAttribute("data-theme", savedTheme);
          document.documentElement.style.colorScheme = savedTheme;
        }
        function toggleTheme() {
          const body = document.body;
          const next = body.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
          body.setAttribute('data-theme', next);
          document.documentElement.style.colorScheme = next;
          window.localStorage.setItem("studyhub-theme", next);
        }
        </script>
      </body>
    </html>
    """, videos=videos, featured=featured, latest=latest, trending=trending, subjects=subjects, playlists=playlists, filter_summary=filter_summary, request=request)


@app.route('/study')
def study_home():
    """Public study-platform landing page built from the stream catalog."""
    subject_filter = (request.args.get('subject') or '').strip()
    date_filter = (request.args.get('date') or '').strip()
    search_query = (request.args.get('q') or '').strip()
    folder_filter = (request.args.get('folder') or '').strip()
    index = build_video_index(subject=subject_filter, date=date_filter, q=search_query, folder=folder_filter)
    videos = index.get("videos", [])
    folders = index.get("folders", [])
    filter_summary = index.get("filter_summary", {})

    return render_template_string("""
    <html lang="hi">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>StudyHub | अध्ययन सामग्री</title>
        <style>
          :root { color-scheme:dark; --bg:#081326; --panel:#101d33; --line:#243d61; --text:#edf4ff; --muted:#9fb0c8; --blue:#2563eb; --blue-light:#60a5fa; --ambient-hue:225; --ambient-hue-alt:15; }
          * { box-sizing:border-box; }
          body { position:relative; isolation:isolate; margin:0; font-family:Inter,"Noto Sans Devanagari","Nirmala UI",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; background:radial-gradient(ellipse at 50% -18%,#17427b 0,var(--bg) 58%); color:var(--text); min-height:100vh; }
          body::before { content:""; position:fixed; z-index:-1; inset:-18%; pointer-events:none; background:radial-gradient(circle at 22% 28%,hsla(var(--ambient-hue),66%,62%,.32),transparent 30%),radial-gradient(circle at 78% 72%,hsla(var(--ambient-hue-alt),64%,64%,.25),transparent 32%); filter:blur(92px); opacity:.48; }
          a { color:var(--blue); }
          .wrap { position:relative; z-index:1; max-width:1320px; margin:0 auto; padding:26px 22px 56px; }
          .topbar { position:sticky; top:10px; z-index:20; display:flex; justify-content:space-between; align-items:center; gap:16px; padding:12px 18px; margin:10px auto 16px; max-width:1320px; border-radius:16px; background:rgba(8,19,38,.94); border:1px solid var(--line); box-shadow:0 12px 34px #0003; }
          .topbar a { color:var(--text); text-decoration:none; font-weight:650; }
          .topbar .right { display:flex; align-items:center; flex-wrap:wrap; justify-content:flex-end; gap:12px; }
          .theme-toggle { border:1px solid #3c5a85; border-radius:10px; padding:8px 11px; background:#15345f; color:var(--text); cursor:pointer; }
          .admin-link { border:0; color:white!important; text-decoration:none; padding:8px 12px; border-radius:10px; background:#2563eb; font:inherit; font-weight:700; cursor:pointer; }
          dialog { width:min(420px,calc(100% - 28px)); padding:0; border:1px solid #3b5f96; border-radius:20px; color:#f8fafc; background:#0d1930; box-shadow:0 28px 90px #0009; }
          dialog::backdrop { background:#020617c9; backdrop-filter:blur(6px); }
          .admin-dialog-form { display:grid; gap:14px; padding:24px; }
          .admin-dialog-heading { display:flex; align-items:center; justify-content:space-between; gap:12px; }
          .admin-dialog-heading h2 { margin:0; font-size:1.35rem; }
          .admin-dialog-close { border:0; border-radius:9px; padding:7px 10px; background:#1d2c46; color:inherit; font-size:1.1rem; cursor:pointer; }
          .admin-dialog-form label { display:grid; gap:6px; color:#c8d7ee; font-weight:650; }
          .admin-dialog-form input { width:100%; min-height:44px; padding:10px 12px; border:1px solid #35527c; border-radius:10px; background:#071326; color:inherit; font:inherit; }
          .admin-dialog-submit { min-height:44px; border:0; border-radius:10px; background:#2563eb; color:white; font:inherit; font-weight:750; cursor:pointer; }
          .admin-dialog-note { margin:0; color:#9fb0c8; font-size:.86rem; }
          .hero { padding:clamp(22px,4vw,42px); border-radius:24px; background:linear-gradient(125deg,#123b82,#1d4ed8 58%,#2563eb); border:1px solid #397ce5; box-shadow:0 22px 55px #0004; }
          .hero h1 { margin:0 0 8px; font-size:clamp(30px,5vw,48px); letter-spacing:-.04em; }
          .hero p { color:#dceaff; max-width:680px; }
          .hero form { align-items:center; }
          .hero input,.hero select,.hero button,.hero form a { min-height:42px; border-radius:11px!important; }
          .hero input,.hero select { border:1px solid #6590d2!important; background:#102a52!important; color:var(--text); }
          .hero input:focus-visible,.hero select:focus-visible,.hero button:focus-visible,.topbar a:focus-visible,.list a:focus-visible,.folder-card:focus-visible { outline:2px solid var(--blue-light); outline-offset:3px; }
          .filter-note { margin-top:10px; color:#dceaff; }
          .grid { display:grid; gap:16px; grid-template-columns:repeat(auto-fit,minmax(min(100%,245px),1fr)); margin-top:18px; }
          .section { margin-top:22px; }
          .section-heading { display:flex; align-items:end; justify-content:space-between; gap:12px; margin-bottom:12px; }
          .section-heading h2 { margin:0; font-size:clamp(20px,3vw,26px); }
          .card { background:linear-gradient(155deg,#12213a,#0d1930); border:1px solid var(--line); border-radius:18px; padding:18px; box-shadow:0 10px 24px #0002; }
          .folder-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr)); gap:12px; }
          .folder-card { display:flex; align-items:center; gap:12px; padding:14px; border:1px solid var(--line); border-radius:14px; background:#10213b; color:var(--text); text-decoration:none; transition:transform .18s ease,border-color .18s ease; }
          .folder-card:hover { transform:translateY(-2px); border-color:var(--blue-light); }
          .folder-icon { display:grid; place-items:center; width:42px; height:42px; flex:none; border-radius:12px; background:#1c4684; font-size:1.2rem; }
          .folder-name { display:block; font-weight:750; }
          .folder-count { display:block; margin-top:3px; color:var(--muted); font-size:.86rem; }
          .list a { color:var(--text); text-decoration:none; }
          .list { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr)); align-content:start; gap:14px; }
          .list a.lesson { display:flex; flex-direction:column; overflow:hidden; min-width:0; padding:0; border:1px solid var(--line); border-radius:14px; background:#0d1930; transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease; }
          .list a.lesson:hover { transform:translateY(-3px); border-color:var(--blue-light); color:var(--text); box-shadow:0 14px 28px #0004; }
          .lesson-thumb { position:relative; overflow:hidden; display:grid; place-items:center; width:100%; aspect-ratio:16/9; background:linear-gradient(135deg,#163d7a,#1d4ed8 55%,#38bdf8); color:#e0f2fe; font-size:1.3rem; font-weight:800; }
          .lesson-thumb img { width:100%; height:100%; object-fit:cover; }
          .lesson-play { position:absolute; right:8px; bottom:8px; display:grid; place-items:center; width:30px; height:30px; border-radius:50%; background:#07111dcc; color:white; font-size:.8rem; }
          .lesson-copy { display:flex; flex:1; flex-direction:column; min-width:0; padding:12px; }
          .lesson-title { display:-webkit-box; overflow:hidden; -webkit-box-orient:vertical; -webkit-line-clamp:2; line-height:1.35; }
          .lesson-meta { margin-top:5px; }
          .lesson-description { display:-webkit-box; overflow:hidden; margin:7px 0 0; color:#b9c9df; font-size:.88rem; line-height:1.4; -webkit-box-orient:vertical; -webkit-line-clamp:2; }
          .lesson-cta { margin-top:auto; padding-top:12px; color:var(--blue-light); font-size:.86rem; font-weight:700; }
          .muted { color:var(--muted); font-size:.92rem; }
          body[data-theme="light"] { color-scheme:light; background:#f2f6fb; color:#122035; }
          body[data-theme="light"]::before { opacity:.15; }
          body[data-theme="light"] .card,body[data-theme="light"] .hero { background:#fff; color:#122035; border-color:#d5e0ed; }
          body[data-theme="light"] .folder-card,body[data-theme="light"] .list a.lesson { background:#fff; color:#122035; border-color:#d5e0ed; }
          body[data-theme="light"] .folder-card:hover,body[data-theme="light"] .list a.lesson:hover { color:#122035; border-color:#2563eb; }
          body[data-theme="light"] .folder-icon { background:#e4efff; }
          body[data-theme="light"] .lesson-cta { color:#1d4ed8; }
          body[data-theme="light"] .lesson-description { color:#52647c; }
          body[data-theme="light"] .muted { color:#52647c; }
          body[data-theme="light"] .topbar { background:#ffffffed; border-color:#d5e0ed; }
          body[data-theme="light"] .topbar a { color:#122035; }
          body[data-theme="light"] .hero p { color:#465b74; }
          body[data-theme="light"] dialog { color:#122035; background:#fff; border-color:#c7d8f0; }
          body[data-theme="light"] .admin-dialog-form label { color:#334155; }
          body[data-theme="light"] .admin-dialog-form input { color:#122035; background:#f8fafc; border-color:#cbd5e1; }
          body[data-theme="light"] .admin-dialog-close { color:#122035; background:#e8eef8; }
          @media(max-width:600px) { .wrap{padding:16px 12px 36px}.topbar{top:6px;margin:6px 8px 14px;padding:10px 12px}.topbar .right{gap:8px}.hero{border-radius:18px}.folder-grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr))} }
        </style>
        <script>
          const ambientPalettes = [[210, 4], [198, 350], [222, 12], [190, 342]];
          const ambientPalette = ambientPalettes[Math.floor(Math.random() * ambientPalettes.length)];
          document.documentElement.style.setProperty("--ambient-hue", ambientPalette[0]);
          document.documentElement.style.setProperty("--ambient-hue-alt", ambientPalette[1]);
        </script>
      </head>
      <body>
        <div class="topbar">
          <div><strong>StudyHub</strong></div>
          <div class="right">
            <a href="/">होम</a>
            <a href="/study">अध्ययन</a>
            <button class="admin-link" type="button" onclick="document.getElementById('admin-login-dialog').showModal()">Admin Login</button>
            <button class="theme-toggle" type="button" aria-label="थीम बदलें" onclick="toggleTheme()">☀️</button>
          </div>
        </div>
        <dialog id="admin-login-dialog" aria-labelledby="admin-login-title">
          <form class="admin-dialog-form" action="/admin/login" method="post">
            <div class="admin-dialog-heading">
              <h2 id="admin-login-title">Admin Login</h2>
              <button class="admin-dialog-close" type="button" aria-label="Close login" onclick="document.getElementById('admin-login-dialog').close()">×</button>
            </div>
            <label for="admin-username">Username<input id="admin-username" name="username" autocomplete="username" required></label>
            <label for="admin-password">Password<input id="admin-password" name="password" type="password" autocomplete="current-password" required></label>
            <p class="admin-dialog-note">Use the credentials configured by the site owner.</p>
            <button class="admin-dialog-submit" type="submit">Sign in</button>
          </form>
        </dialog>
        <div class="wrap">
          <div class="hero">
            <h1>आपकी अध्ययन सामग्री</h1>
            <p>अपने lessons खोजें, folders के अनुसार browse करें और पढ़ाई जारी रखें।</p>
            <div class="muted" style="margin-top:8px;">होम / अध्ययन{% if filter_summary.subject %} / {{ filter_summary.subject }}{% endif %}</div>
            <form method="get" action="/study" style="margin-top:12px; display:flex; gap:8px; flex-wrap:wrap;">
              <input type="text" name="q" value="{{ request.args.get('q','') }}" placeholder="Search videos or subjects" aria-label="Search videos or subjects" style="padding:10px; border-radius:8px; border:1px solid #1d4ed8; min-width:220px;" />
              <input type="text" name="subject" value="{{ request.args.get('subject','') }}" placeholder="Subject" aria-label="Filter by subject" style="padding:10px; border-radius:8px; border:1px solid #1d4ed8; min-width:140px;" />
              <select name="folder" aria-label="Filter by folder" style="padding:10px; border-radius:8px; min-width:170px;">
                <option value="">All folders</option>
                {% for folder in folders %}<option value="{{ folder.name }}" {% if request.args.get('folder') == folder.name %}selected{% endif %}>{{ folder.name }} ({{ folder.count }})</option>{% endfor %}
              </select>
              <input type="text" name="date" value="{{ request.args.get('date','') }}" placeholder="Date (YYYY-MM-DD)" aria-label="Filter by date" style="padding:10px; border-radius:8px; border:1px solid #1d4ed8; min-width:160px;" />
              <button type="submit" style="padding:10px 14px; border-radius:8px; border:none; background:#2563eb; color:white; font-weight:700;">🔎 Search</button>
              <a href="/study" style="padding:10px 14px; border-radius:8px; background:#173b70; color:white; text-decoration:none;">Clear</a>
            </form>
            {% if filter_summary.subject or filter_summary.date or filter_summary.q or filter_summary.folder %}
            <p class="filter-note">Showing filtered results{% if filter_summary.subject %} · Subject: {{ filter_summary.subject }}{% endif %}{% if filter_summary.folder %} · Folder: {{ filter_summary.folder }}{% endif %}{% if filter_summary.date %} · Date: {{ filter_summary.date }}{% endif %}{% if filter_summary.q %} · Search: {{ filter_summary.q }}{% endif %}</p>
            {% endif %}
          </div>
          <section class="section" aria-labelledby="folders-title">
            <div class="section-heading">
              <h2 id="folders-title">📁 Folders</h2>
              <span class="muted">{{ folders|length }} folders</span>
            </div>
            {% if folders %}
              <div class="folder-grid">
                {% for folder in folders %}
                  <a class="folder-card" href="/study?folder={{ folder.name|urlencode }}">
                    <span class="folder-icon" aria-hidden="true">📁</span>
                    <span><span class="folder-name">{{ folder.name }}</span><span class="folder-count">{{ folder.count }} lessons</span></span>
                  </a>
                {% endfor %}
              </div>
            {% else %}
              <div class="card muted">No folders yet. Assign folders to videos from the admin media library.</div>
            {% endif %}
          </section>
          <section class="section" aria-labelledby="videos-title">
            <div class="section-heading">
              <h2 id="videos-title">🎬 Videos</h2>
              <span class="muted">{{ videos|length }} videos</span>
            </div>
            {% if videos %}
              <div class="list">
                {% for item in videos %}
                  <a class="lesson" href="{{ item.watch_url }}">
                    <div class="lesson-thumb">
                      {% if item.thumbnail_url %}<img src="{{ item.thumbnail_url }}" alt="" loading="lazy" decoding="async" />{% else %}<span>{{ (item.subject or 'Study')[:2] }}</span>{% endif %}
                      <span class="lesson-play" aria-hidden="true">▶</span>
                    </div>
                    <div class="lesson-copy">
                      <strong class="lesson-title">{{ item.title }}</strong>
                      <div class="muted lesson-meta">{{ item.subject }} · {{ item.folder or 'General' }}</div>
                      {% if item.description %}<p class="lesson-description">{{ item.description }}</p>{% endif %}
                      <div class="lesson-cta">▶ Watch lesson</div>
                    </div>
                  </a>
                {% endfor %}
              </div>
            {% else %}
              <div class="card muted">No videos match this search yet.</div>
            {% endif %}
          </section>
        </div>
        <script>
        const savedTheme = window.localStorage.getItem("studyhub-theme");
        if (savedTheme === "light" || savedTheme === "dark") {
          document.body.setAttribute("data-theme", savedTheme);
          document.documentElement.style.colorScheme = savedTheme;
        }
        function toggleTheme() {
          const body = document.body;
          const next = body.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
          body.setAttribute('data-theme', next);
          document.documentElement.style.colorScheme = next;
          window.localStorage.setItem("studyhub-theme", next);
        }
        </script>
      </body>
    </html>
    """, videos=videos, folders=folders, filter_summary=filter_summary, request=request)


@app.route('/go')
def public_study_redirect():
    """Redirect to the public study catalog, optionally pre-filtered by subject/date/query."""
    subject = (request.args.get('subject') or '').strip()
    date = (request.args.get('date') or '').strip()
    q = (request.args.get('q') or '').strip()
    folder = (request.args.get('folder') or '').strip()
    target = build_public_study_url(request.url_root, subject=subject, date=date, q=q, folder=folder)
    return redirect(target, code=302)


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    return admin_login_view()


@app.route('/admin/dashboard')
def admin_dashboard():
    return admin_dashboard_view()


@app.route('/admin/update/<token>', methods=['POST'])
def admin_update_entry(token):
    return admin_update_entry_view(token)


@app.route('/admin/preview/<token>')
def admin_preview(token):
    return admin_preview_view(token)


@app.route('/admin/logout')
def admin_logout():
    return admin_logout_view()


@app.route('/admin/toggle-featured/<token>', methods=['POST'])
def admin_toggle_featured(token):
    return toggle_featured_view(token)


@app.route('/admin/toggle-trending/<token>', methods=['POST'])
def admin_toggle_trending(token):
    return toggle_trending_view(token)


@app.route('/admin/delete/<token>', methods=['POST'])
def admin_delete_entry(token):
    return delete_entry_view(token)


@app.route('/study/watch/<token>')
def study_watch_page(token):
    """Render a public stream player or an official YouTube embed."""
    video = None
    for entry in load_catalog_entries():
        if str(entry.get("token")) == str(token):
            video = entry
            break

    if not video:
        abort(404)
    if video.get("expired") or is_stream_link_expired(video):
        abort(404)
    if str(video.get("status") or "approved").lower() == "rejected" and not is_admin():
        abort(404)
    if video.get("source") == "youtube" and not re.fullmatch(
        r"[A-Za-z0-9_-]{11}", video.get("youtube_video_id") or ""
    ):
        abort(404)
    if video.get("source") == "telegram":
        telegram_url = urlsplit(video.get("telegram_url") or "")
        if (
            telegram_url.scheme != "https"
            or telegram_url.hostname != "t.me"
            or not re.fullmatch(r"/[A-Za-z0-9_]{5,32}/\d+", telegram_url.path)
            or "embed=1" not in telegram_url.query.split("&")
        ):
            abort(404)

    related_videos = []
    for entry in load_catalog_entries():
        if str(entry.get("subject")) == str(video.get("subject")) and str(entry.get("token")) != str(token):
            related_videos.append(entry)
    related_videos = related_videos[:6]

    return render_template_string("""
    <html>
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{{ video.title }}</title>
        <style>
          body { margin:0; font-family:Inter, Arial, sans-serif; background:#020617; color:#f8fafc; }
          .wrap { max-width: 980px; margin:0 auto; padding:24px; }
          .player { border-radius:18px; overflow:hidden; background:#111827; border:1px solid #334155; aspect-ratio:16/9; }
          video, .player iframe { width:100%; height:100%; display:block; background:#000; border:0; }
          .meta { padding:16px; background:#111827; border-top:1px solid #334155; }
          .pill { display:inline-block; background:#2563eb; padding:4px 8px; border-radius:999px; font-size:0.8rem; margin-right:6px; }
          a { color:#93c5fd; }
        </style>
      </head>
      <body>
        <div class="wrap">
          <div class="player">
            {% if video.source == 'youtube' and video.youtube_video_id %}
            <iframe
              src="https://www.youtube-nocookie.com/embed/{{ video.youtube_video_id }}"
              title="{{ video.title }}"
              loading="lazy"
              referrerpolicy="strict-origin-when-cross-origin"
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
              allowfullscreen></iframe>
            {% elif video.source == 'telegram' and video.telegram_url %}
            <iframe
              src="{{ video.telegram_url|e }}"
              title="{{ video.title|e }}"
              loading="lazy"
              referrerpolicy="strict-origin-when-cross-origin"
              allow="autoplay; encrypted-media; picture-in-picture"
              allowfullscreen></iframe>
            {% else %}
            <video controls autoplay playsinline>
              <source src="{{ video.stream_url }}" />
            </video>
            {% endif %}
          </div>
          <div class="meta">
            <h1>{{ video.title }}</h1>
            <div>
              <span class="pill">{{ video.subject }}</span>
              <span class="pill">{{ video.category }}</span>
            </div>
            <p>{{ video.description or 'Study video from the Safe Repo media archive.' }}</p>
            <div style="display:flex; gap:8px; flex-wrap:wrap; margin:12px 0;">
              {% if video.source == 'youtube' and video.youtube_url %}
              <a href="{{ video.youtube_url }}" target="_blank" rel="noopener noreferrer">Open original on YouTube</a>
              {% elif video.source == 'telegram' %}
              <a href="{{ video.player_url }}" target="_blank" rel="noopener noreferrer">Open website player</a>
              {% else %}
              <a href="{{ video.player_url }}" target="_blank">Open player page</a>
              <a href="{{ video.stream_url }}" target="_blank">Open direct stream</a>
              <a href="{{ video.stream_url }}?download=1" target="_blank">Download</a>
              {% endif %}
              <a href="javascript:void(0);" onclick="copyLink()">Copy link</a>
            </div>
            {% if related_videos %}
            <div style="margin-top:10px;">
              <strong>More in this subject</strong>
              <ul>
                {% for item in related_videos %}
                <li><a href="/study/watch/{{ item.token }}">{{ item.title }}</a></li>
                {% endfor %}
              </ul>
            </div>
            {% endif %}
          </div>
        </div>
        <script>
          function copyLink() {
            navigator.clipboard.writeText(window.location.href).then(() => alert('Link copied'));
          }
          {% if video.source != 'youtube' and video.source != 'telegram' %}
          const studyVideo = document.querySelector('.player video');
          if (studyVideo && 'mediaSession' in navigator) {
            try {
              navigator.mediaSession.metadata = new MediaMetadata({
                title: {{ video.title|tojson }},
                artist: {{ video.subject|tojson }},
                album: 'Study Library'
              });
            } catch {}
            const seekStudyVideo = offset => {
              if (studyVideo.readyState < 1) return;
              const end = Number.isFinite(studyVideo.duration) ? studyVideo.duration : Infinity;
              studyVideo.currentTime = Math.max(0, Math.min(end, studyVideo.currentTime + offset));
            };
            const setStudyMediaAction = (action, handler) => {
              try { navigator.mediaSession.setActionHandler(action, handler); } catch {}
            };
            setStudyMediaAction('seekbackward', () => seekStudyVideo(-10));
            setStudyMediaAction('seekforward', () => seekStudyVideo(10));
            setStudyMediaAction('seekto', details => {
              if (Number.isFinite(details.seekTime)) {
                studyVideo.currentTime = Math.max(0, Math.min(studyVideo.duration || Infinity, details.seekTime));
              }
            });
            const updateStudyPosition = () => {
              if (!navigator.mediaSession.setPositionState ||
                  !Number.isFinite(studyVideo.duration) || studyVideo.duration <= 0) return;
              try {
                navigator.mediaSession.setPositionState({
                  duration: studyVideo.duration,
                  playbackRate: studyVideo.playbackRate,
                  position: Math.min(studyVideo.currentTime, studyVideo.duration)
                });
              } catch {}
            };
            studyVideo.addEventListener('timeupdate', updateStudyPosition);
            studyVideo.addEventListener('durationchange', updateStudyPosition);
            studyVideo.addEventListener('seeked', updateStudyPosition);
            studyVideo.addEventListener('ratechange', updateStudyPosition);
            studyVideo.addEventListener('play', () => { navigator.mediaSession.playbackState = 'playing'; });
            studyVideo.addEventListener('pause', () => { navigator.mediaSession.playbackState = 'paused'; });
          }
          {% endif %}
        </script>
      </body>
    </html>
    """, video=video, related_videos=related_videos)


@app.route('/thumbnail/<token>')
def stream_thumbnail(token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", token):
        abort(404)
    thumbnail_path = get_stream_thumbnail_path(token)
    if not thumbnail_path:
        abort(404)
    return send_file(
        thumbnail_path,
        mimetype="image/jpeg",
        conditional=True,
        max_age=86400,
    )


@app.route('/health')
def health_check():
    """Report web and bot subprocess readiness."""
    process = BOT_PROCESS
    if process is None:
        return jsonify({"status": "starting", "bot": "starting"}), 503
    exit_code = process.poll()
    if exit_code is not None:
        return jsonify(
            {
                "status": "degraded",
                "bot": "stopped",
                "last_exit_code": BOT_LAST_EXIT if BOT_LAST_EXIT is not None else exit_code,
            }
        ), 503
    return jsonify({"status": "ok", "bot": "running"}), 200


@app.route('/catalog')
def catalog_page():
    """Show a browseable catalog of generated stream links."""
    subject_filter = (request.args.get('subject') or '').strip()
    date_filter = (request.args.get('date') or '').strip()
    search_query = (request.args.get('q') or '').strip().lower()
    entries = read_stream_entries()
    entries = [
        entry for entry in entries
        if str(entry.get("status") or "approved").lower() != "rejected"
    ]

    filtered = []
    for entry in entries:
        title = str(entry.get('title', '') or '').lower()
        subject = str(entry.get('subject', '') or '').lower()
        description = str(entry.get('description', '') or '').lower()
        if search_query and search_query not in title and search_query not in subject and search_query not in description:
            continue
        if subject_filter and str(entry.get('subject', '')).lower() != subject_filter.lower():
            continue
        if date_filter and str(entry.get('date', '')) != date_filter:
            continue
        filtered.append(entry)
    filtered.sort(key=lambda item: item.get('timestamp', ''), reverse=True)

    subjects = sorted({str(entry.get('subject', 'General')) for entry in entries})
    dates = sorted({str(entry.get('date', '')) for entry in entries if entry.get('date')})

    return render_template_string("""
    <html>
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>LinkByRK Catalog</title>
        <style>
          body { font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: #f8fafc; }
          .wrap { max-width: 1100px; margin: 0 auto; padding: 24px; }
          .filters { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
          input, select, button { padding: 8px 10px; border-radius: 6px; border: 1px solid #334155; background: #111827; color: #f8fafc; }
          .card { background: #111827; border: 1px solid #334155; border-radius: 12px; padding: 16px; margin-bottom: 14px; }
          .meta-line { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 8px; }
          .topline { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; }
          .pill { display: inline-block; background: #2563eb; color: white; padding: 4px 8px; border-radius: 999px; font-size: 0.8rem; }
          .actions a, .actions button { display: inline-block; margin-right: 8px; margin-top: 8px; color: #93c5fd; text-decoration: none; }
          .muted { color: #94a3b8; font-size: 0.95rem; }
          .desc { margin: 8px 0; color: #e2e8f0; }
        </style>
      </head>
      <body>
        <div class="wrap">
          <h1>LinkByRK Catalog</h1>
          <p class="muted">Browse links by subject, date, and description.</p>
          <form class="filters" method="get" action="/catalog">
            <input type="text" name="q" placeholder="Search title / subject / description" value="{{ request.args.get('q','') }}" />
            <select name="subject">
              <option value="">All subjects</option>
              {% for subject in subjects %}
              <option value="{{ subject }}" {% if subject_filter == subject %}selected{% endif %}>{{ subject }}</option>
              {% endfor %}
            </select>
            <select name="date">
              <option value="">All dates</option>
              {% for date in dates %}
              <option value="{{ date }}" {% if date_filter == date %}selected{% endif %}>{{ date }}</option>
              {% endfor %}
            </select>
            <button type="submit">Filter</button>
            <a href="/catalog" style="color:#93c5fd; padding: 8px 0;">Clear</a>
          </form>
          {% if filtered %}
            {% for entry in filtered %}
            <div class="card">
              <div class="topline">
                <div>
                  <strong>{{ entry.title or entry.subject or 'Untitled' }}</strong>
                  <div class="meta-line">
                    <span class="pill">{{ entry.subject or 'General' }}</span>
                    <span class="muted">{{ entry.date }} · {{ entry.timestamp }}</span>
                  </div>
                </div>
              </div>
              {% if entry.description %}<div class="desc">{{ entry.description }}</div>{% endif %}
              <div class="actions">
                <a href="{{ entry.player_url }}" target="_blank">▶ Open Player</a>
                <a href="{{ entry.stream_url }}" target="_blank">🔗 Open Direct Link</a>
                <button onclick="navigator.clipboard.writeText('{{ entry.stream_url }}')">📋 Copy Stream</button>
                <button onclick="navigator.clipboard.writeText('{{ entry.player_url }}')">📋 Copy Player</button>
              </div>
            </div>
            {% endfor %}
          {% else %}
            <div class="card">No links yet.</div>
          {% endif %}
        </div>
      </body>
    </html>
    """, subjects=subjects, dates=dates, filtered=filtered, subject_filter=subject_filter, date_filter=date_filter)


def build_stream_response(path, as_attachment=False):
    """Build a browser-friendly response for stream and download requests."""
    if not os.path.exists(path):
        return None

    mime_type, _ = mimetypes.guess_type(path)
    if not mime_type:
        mime_type = "application/octet-stream"

    try:
        response = send_file(
            path,
            mimetype=mime_type,
            as_attachment=as_attachment,
            download_name=os.path.basename(path),
            conditional=True,
        )
    except RuntimeError:
        with app.test_request_context('/'):
            response = send_file(
                path,
                mimetype=mime_type,
                as_attachment=as_attachment,
                download_name=os.path.basename(path),
                conditional=True,
            )

    response.headers['Content-Type'] = mime_type
    response.headers['Content-Disposition'] = 'inline' if not as_attachment else 'attachment; filename="%s"' % os.path.basename(path)
    return response


def build_quality_variant(source_path, token, quality):
    if quality not in QUALITY_HEIGHTS:
        raise ValueError("Unsupported video quality.")
    if os.path.splitext(source_path)[1].lower() not in {".mp4", ".m4v", ".mov", ".mkv", ".webm"}:
        raise ValueError("Quality conversion is only available for video files.")

    try:
        max_source_bytes = int(os.environ.get("MAX_QUALITY_SOURCE_MB", "750")) * 1024 * 1024
    except ValueError:
        max_source_bytes = 750 * 1024 * 1024
    if os.path.getsize(source_path) > max_source_bytes:
        raise ValueError("This file is too large for on-demand quality conversion. Use Original quality.")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Video quality conversion is unavailable on this server.")

    variant_dir = Path(source_path).parent / ".variants" / token
    variant_dir.mkdir(parents=True, exist_ok=True)
    output_path = variant_dir / f"{quality}.mp4"
    if output_path.exists() and output_path.stat().st_size:
        return str(output_path)

    temporary_path = variant_dir / f"{quality}.{uuid.uuid4().hex}.tmp.mp4"
    with _quality_lock:
        if output_path.exists() and output_path.stat().st_size:
            return str(output_path)
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-i", source_path,
            "-map", "0:v:0",
            "-map", "0:a?",
            "-vf", f"scale=-2:min({QUALITY_HEIGHTS[quality]}\\,ih)",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "26",
            "-c:a", "aac",
            "-b:a", "128k",
            "-movflags", "+faststart",
            str(temporary_path),
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, timeout=900)
            os.replace(temporary_path, output_path)
        except subprocess.TimeoutExpired as error:
            raise RuntimeError("Quality conversion took too long. Use Original quality.") from error
        except subprocess.CalledProcessError as error:
            app.logger.warning("ffmpeg quality conversion failed: %s", error.stderr[-1000:])
            raise RuntimeError("Could not convert this video to the selected quality.") from error
        finally:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
    return str(output_path)


def _require_published_or_admin(token):
    catalog_entry = get_stream_entry(token)
    if not catalog_entry:
        abort(404)
    if is_stream_link_expired(catalog_entry):
        abort(404)
    if (
        str(catalog_entry.get("status") or "approved").lower() == "rejected"
        and not is_admin()
    ):
        abort(404)


@app.route('/stream/<token>')
def stream_media(token):
    """Serve a cached media file as a direct HTTP stream."""
    if not re.fullmatch(r"[a-f0-9]{32}", token):
        abort(404)
    _require_published_or_admin(token)
    entry = get_stream_file(token)
    if not entry:
        abort(404)

    path = entry["file_path"]
    response = build_stream_response(path, as_attachment=request.args.get("download") == "1")
    if response is None:
        abort(404)
    return response


@app.route('/stream/<token>/<quality>')
def stream_quality(token, quality):
    if not re.fullmatch(r"[a-f0-9]{32}", token):
        abort(404)
    if quality not in QUALITY_HEIGHTS:
        abort(404)
    _require_published_or_admin(token)
    entry = get_stream_file(token)
    if not entry:
        abort(404)
    try:
        path = build_quality_variant(entry["file_path"], token, quality)
    except ValueError as error:
        return str(error), 422
    except RuntimeError as error:
        return str(error), 503
    response = build_stream_response(path)
    if response is None:
        abort(404)
    return response


@app.route('/player/<token>')
def player_page(token):
    """Render a responsive player with quality and external-player controls."""
    if not re.fullmatch(r"[a-f0-9]{32}", token):
        abort(404)
    _require_published_or_admin(token)
    entry = get_stream_file(token)
    if not entry:
        abort(404)

    base_url = get_public_base_url()
    can_transcode = Path(entry["file_path"]).suffix.lower() in {
        ".mp4",
        ".m4v",
        ".mov",
        ".mkv",
        ".webm",
    }
    stream_url = f"{base_url}/stream/{token}"
    player_url = f"{base_url}/player/{token}"
    quality_urls = {
        quality: f"{base_url}/stream/{token}/{quality}"
        for quality in QUALITY_HEIGHTS
    }
    parsed_stream = urlsplit(stream_url)
    intent_target = f"{parsed_stream.netloc}{parsed_stream.path}"
    vlc_intent = (
        f"intent://{intent_target}#Intent;scheme={parsed_stream.scheme};"
        "package=org.videolan.vlc;type=video/*;end"
    )
    mx_intent = (
        f"intent://{intent_target}#Intent;scheme={parsed_stream.scheme};"
        "package=com.mxtech.videoplayer.ad;type=video/*;end"
    )
    entry_meta = get_stream_entry(token)
    title = (entry_meta or {}).get("title") or "Media Player"
    description = (entry_meta or {}).get("description") or ""
    subject = (entry_meta or {}).get("subject") or "General"
    return render_template_string(
        """
        <!doctype html>
        <html lang="en">
          <head>
            <meta charset="utf-8" />
            <meta name="viewport" content="width=device-width, initial-scale=1" />
            <meta name="theme-color" content="#101513" />
            <title>{{ title|e }} · LinkByRK Player</title>
            <style>
              :root { color-scheme: dark; --page:#101513; --panel:#191f1c; --line:#343c37; --text:#f2f5f2; --muted:#aab5ad; --accent:#b9f36b; }
              * { box-sizing:border-box; }
              body { margin:0; background:radial-gradient(ellipse at 50% -20%,#2b3930 0,var(--page) 54%); color:var(--text); font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif; }
              a { color:inherit; text-decoration:none; }
              .shell { max-width:1040px; margin:auto; padding:24px 18px 36px; }
              .masthead { display:flex; align-items:center; justify-content:space-between; gap:16px; margin-bottom:18px; }
              .brand { color:var(--accent); font-weight:750; letter-spacing:.04em; }
              .brand-stack { display:flex; flex-direction:column; line-height:1.2; }
              .byline { color:var(--muted); font-size:11px; font-weight:500; letter-spacing:0; }
              .title { margin:0; font-size:clamp(20px,4vw,32px); line-height:1.2; overflow-wrap:anywhere; }
              .subject { margin-top:5px; color:var(--muted); }
              .video-frame { position:relative; overflow:hidden; aspect-ratio:16/9; background:#050706; border:1px solid var(--line); border-radius:12px; }
              video { display:block; width:100%; height:100%; object-fit:contain; background:#050706; }
              video.fit-cover { object-fit:cover; }
              video.rotated { transform:rotate(90deg) scale(.56); }
              .control-panel { margin-top:12px; padding:14px; background:var(--panel); border:1px solid var(--line); border-radius:10px; }
              .seek-row { display:grid; grid-template-columns:auto 1fr auto; align-items:center; gap:12px; color:var(--muted); font-variant-numeric:tabular-nums; }
              input[type=range] { width:100%; accent-color:var(--accent); }
              .controls { display:flex; align-items:center; gap:9px; flex-wrap:wrap; margin-top:14px; }
              button,select { min-height:40px; padding:8px 12px; color:var(--text); background:#252c28; border:1px solid #414a44; border-radius:7px; font:inherit; }
              button { cursor:pointer; }
              button:hover,a.action:hover { border-color:var(--accent); color:var(--accent); }
              button:focus-visible,select:focus-visible,a:focus-visible,input:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
              .setting { display:flex; align-items:center; gap:8px; color:var(--muted); }
              .volume { width:100px!important; }
              .status { min-height:22px; margin-top:10px; color:var(--muted); font-size:13px; }
              .actions { display:flex; flex-wrap:wrap; gap:9px; margin-top:14px; }
              a.action { display:inline-flex; min-height:40px; align-items:center; padding:8px 12px; border:1px solid var(--line); border-radius:7px; background:#202722; }
              .details { margin-top:18px; padding-top:16px; border-top:1px solid var(--line); color:#d5ddd7; white-space:pre-wrap; overflow-wrap:anywhere; }
              .note { margin-top:12px; color:var(--muted); font-size:13px; }
              @media(max-width:600px) { .shell{padding:16px 12px 26px}.control-panel{padding:10px}.controls{gap:7px}.setting{flex:1 1 44%;justify-content:space-between}.video-frame{aspect-ratio:16/9;border-radius:8px} }
            </style>
          </head>
          <body>
            <main class="shell">
              <header class="masthead"><div class="brand-stack"><a class="brand" href="/">LINKBYRK / PLAYER</a><span class="byline">Made by Rk</span></div><a class="action" href="{{ player_url|e }}">↗ Open page</a></header>
              <h1 class="title">{{ title|e }}</h1>
              <div class="subject">{{ subject|e }}</div>
              <section class="video-frame" id="frame" aria-label="Video player">
                <video id="video" controls playsinline preload="metadata" poster=""></video>
              </section>
              <section class="control-panel" aria-label="Playback controls">
                <div class="seek-row"><span id="current">0:00</span><input id="seek" type="range" min="0" max="1000" value="0" aria-label="Seek"/><span id="duration">0:00</span></div>
                <div class="controls">
                  <button id="back" type="button" title="Back 10 seconds">−10</button>
                  <button id="play" type="button" title="Play or pause">Play</button>
                  <button id="forward" type="button" title="Forward 10 seconds">+10</button>
                  <label class="setting" for="quality">Quality<select id="quality"><option value="original" selected>Original</option><option value="auto">Auto</option><option value="360p">360p</option><option value="480p">480p</option><option value="720p">720p</option><option value="1080p">1080p</option></select></label>
                  <label class="setting" for="speed">Speed<select id="speed"><option value="0.25">0.25×</option><option value="0.5">0.5×</option><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="1.75">1.75×</option><option value="2">2×</option><option value="2.25">2.25×</option><option value="2.5">2.5×</option><option value="2.75">2.75×</option><option value="3">3×</option><option value="3.25">3.25×</option><option value="3.5">3.5×</option><option value="3.75">3.75×</option><option value="4">4×</option></select></label>
                  <button id="mute" type="button" title="Mute or unmute">Mute</button>
                  <label class="setting" for="volume">Volume<input class="volume" id="volume" type="range" min="0" max="1" step="0.01" value="1" aria-label="Volume"/></label>
                  <button id="loop" type="button" aria-pressed="false" title="Repeat video">Repeat off</button>
                  <button id="rotate" type="button" title="Rotate video 90 degrees">Rotate</button>
                  <button id="fit" type="button" aria-pressed="false" title="Toggle fit and fill">Fit</button>
                  <button id="pip" type="button" title="Picture in picture">PiP</button>
                  <button id="fullscreen" type="button" title="Fullscreen">Fullscreen</button>
                </div>
                <div class="status" id="status" role="status">Choose quality, then press play.</div>
                <nav class="actions" aria-label="Video links">
                  <a class="action" href="{{ stream_url|e }}" target="_blank" rel="noopener">Direct stream</a>
                  <a class="action" href="{{ stream_url|e }}?download=1">Download</a>
                  <a class="action" href="{{ vlc_intent|e }}">Open in VLC (Android)</a>
                  <a class="action" href="{{ mx_intent|e }}">Open in MX Player (Android)</a>
                  <button id="copy" type="button">Copy stream link</button>
                  <button id="share" type="button">Share player</button>
                </nav>
                {% if description %}<div class="details">{{ description|e }}</div>{% endif %}
                <div class="note">Auto quality selects a cached 360p–1080p version based on device and connection. First use of a quality may take a moment to prepare. Original opens the uploaded file directly. Keyboard: Space/K play, ←/→ seek, ↑/↓ volume, [/] speed, M mute, F fullscreen.</div>
              </section>
            </main>
            <script>
              const video = document.getElementById('video');
              const streamUrl = {{ stream_url|tojson }};
              const playerUrl = {{ player_url|tojson }};
              const mediaTitle = {{ title|tojson }};
              const mediaSubject = {{ subject|tojson }};
              const qualityUrls = {{ quality_urls|tojson }};
              const canTranscode = {{ can_transcode|tojson }};
              const qualitySelect = document.getElementById('quality');
              const speedSelect = document.getElementById('speed');
              const status = document.getElementById('status');
              const seek = document.getElementById('seek');
              let selectedQuality = 'auto';
              let compatibilityFallbackAttempted = false;
              let seeking = false;
              function autoQuality() {
                const connection = navigator.connection || navigator.mozConnection || navigator.webkitConnection;
                const viewHeight = Math.max(window.innerHeight, window.innerWidth) * (window.devicePixelRatio || 1);
                const slow = connection && (connection.saveData || connection.downlink < 1.5 || /2g/.test(connection.effectiveType || ''));
                if (slow || viewHeight < 600) return '360p';
                if ((connection && connection.downlink < 5) || viewHeight < 1000) return '480p';
                if (viewHeight >= 1500 && (!connection || connection.downlink >= 10)) return '1080p';
                return '720p';
              }
              function formatTime(seconds) {
                if (!Number.isFinite(seconds)) return '0:00';
                const total = Math.floor(seconds);
                return Math.floor(total / 60) + ':' + String(total % 60).padStart(2, '0');
              }
              function seekBy(offset) {
                if (video.readyState < 1) return;
                const end = Number.isFinite(video.duration) ? video.duration : Infinity;
                video.currentTime = Math.max(0, Math.min(end, video.currentTime + offset));
                status.textContent = offset < 0 ? 'Rewound 10 seconds.' : 'Skipped forward 10 seconds.';
              }
              function updateMediaSessionPosition() {
                if (!navigator.mediaSession || !navigator.mediaSession.setPositionState ||
                    !Number.isFinite(video.duration) || video.duration <= 0) return;
                try {
                  navigator.mediaSession.setPositionState({
                    duration: video.duration,
                    playbackRate: video.playbackRate,
                    position: Math.min(video.currentTime, video.duration)
                  });
                } catch {}
              }
              function setMediaAction(action, handler) {
                try { navigator.mediaSession.setActionHandler(action, handler); } catch {}
              }
              if ('mediaSession' in navigator) {
                try {
                  navigator.mediaSession.metadata = new MediaMetadata({
                    title: mediaTitle,
                    artist: mediaSubject,
                    album: 'LinkByRK Player'
                  });
                } catch {}
                setMediaAction('seekbackward', () => seekBy(-10));
                setMediaAction('seekforward', () => seekBy(10));
                setMediaAction('seekto', details => {
                  if (Number.isFinite(details.seekTime)) {
                    video.currentTime = Math.max(0, Math.min(video.duration || Infinity, details.seekTime));
                  }
                });
              }
              function setQuality(value) {
                selectedQuality = value;
                const target = value === 'original' ? streamUrl : qualityUrls[value === 'auto' ? autoQuality() : value];
                const wasPlaying = !video.paused;
                const time = video.currentTime || 0;
                const speed = video.playbackRate;
                status.textContent = value === 'original' ? 'Loading original quality…' : 'Preparing ' + (value === 'auto' ? 'automatic ' : '') + (value === 'auto' ? autoQuality() : value) + '…';
                video.src = target;
                video.load();
                video.addEventListener('loadedmetadata', function restore() {
                  video.currentTime = Math.min(time, video.duration || time);
                  video.playbackRate = speed;
                  status.textContent = 'Ready · ' + (value === 'original' ? 'Original' : value === 'auto' ? 'Auto · ' + autoQuality() : value);
                  if (wasPlaying) video.play().catch(() => {});
                }, {once:true});
              }
              qualitySelect.addEventListener('change', () => setQuality(qualitySelect.value));
              speedSelect.addEventListener('change', () => { video.playbackRate = Number(speedSelect.value); });
              video.addEventListener('timeupdate', () => {
                if (!seeking && Number.isFinite(video.duration) && video.duration > 0) seek.value = String(Math.floor(video.currentTime / video.duration * 1000));
                document.getElementById('current').textContent = formatTime(video.currentTime);
              });
              video.addEventListener('durationchange', () => { document.getElementById('duration').textContent = formatTime(video.duration); });
              video.addEventListener('timeupdate', updateMediaSessionPosition);
              video.addEventListener('durationchange', updateMediaSessionPosition);
              video.addEventListener('seeked', updateMediaSessionPosition);
              video.addEventListener('ratechange', updateMediaSessionPosition);
              video.addEventListener('play', () => {
                document.getElementById('play').textContent = 'Pause';
                if (navigator.mediaSession) navigator.mediaSession.playbackState = 'playing';
              });
              video.addEventListener('pause', () => {
                document.getElementById('play').textContent = 'Play';
                if (navigator.mediaSession) navigator.mediaSession.playbackState = 'paused';
              });
              video.addEventListener('error', () => {
                const errorCode = video.error && video.error.code;
                if (canTranscode && selectedQuality === 'original' && !compatibilityFallbackAttempted &&
                    (errorCode === MediaError.MEDIA_ERR_DECODE ||
                     errorCode === MediaError.MEDIA_ERR_SRC_NOT_SUPPORTED)) {
                  compatibilityFallbackAttempted = true;
                  qualitySelect.value = 'auto';
                  status.textContent = 'Original format is not browser-compatible. Trying a compatible version…';
                  setQuality('auto');
                  video.addEventListener('loadedmetadata', () => {
                    video.play().catch(() => { status.textContent = 'Compatible version ready. Press Play to start.'; });
                  }, {once:true});
                  return;
                }
                status.textContent = 'Playback failed. Try another quality or open the direct stream in VLC/MX Player.';
              });
              seek.addEventListener('input', () => { seeking = true; document.getElementById('current').textContent = formatTime(Number(seek.value) / 1000 * video.duration); });
              seek.addEventListener('change', () => { if (Number.isFinite(video.duration)) video.currentTime = Number(seek.value) / 1000 * video.duration; seeking = false; });
              document.getElementById('play').addEventListener('click', () => video.paused ? video.play().catch(() => {}) : video.pause());
              document.getElementById('back').addEventListener('click', () => seekBy(-10));
              document.getElementById('forward').addEventListener('click', () => seekBy(10));
              document.getElementById('volume').addEventListener('input', event => { video.volume = Number(event.target.value); video.muted = video.volume === 0; });
              video.addEventListener('volumechange', () => {
                document.getElementById('volume').value = String(video.muted ? 0 : video.volume);
                document.getElementById('mute').textContent = video.muted ? 'Unmute' : 'Mute';
              });
              document.getElementById('mute').addEventListener('click', event => { video.muted = !video.muted; event.currentTarget.textContent = video.muted ? 'Unmute' : 'Mute'; });
              document.getElementById('loop').addEventListener('click', event => {
                video.loop = !video.loop;
                event.currentTarget.textContent = video.loop ? 'Repeat on' : 'Repeat off';
                event.currentTarget.setAttribute('aria-pressed', String(video.loop));
              });
              document.getElementById('rotate').addEventListener('click', () => video.classList.toggle('rotated'));
              document.getElementById('fit').addEventListener('click', event => {
                video.classList.toggle('fit-cover');
                const isCover = video.classList.contains('fit-cover');
                event.currentTarget.textContent = isCover ? 'Fill' : 'Fit';
                event.currentTarget.setAttribute('aria-pressed', String(isCover));
              });
              document.getElementById('fullscreen').addEventListener('click', async () => {
                try {
                  if (document.fullscreenElement) await document.exitFullscreen();
                  else await document.getElementById('frame').requestFullscreen();
                } catch { status.textContent = 'Fullscreen is not supported by this browser.'; }
              });
              document.addEventListener('fullscreenchange', () => {
                document.getElementById('fullscreen').textContent = document.fullscreenElement ? 'Exit fullscreen' : 'Fullscreen';
              });
              document.getElementById('pip').addEventListener('click', async () => { try { if (document.pictureInPictureElement) await document.exitPictureInPicture(); else await video.requestPictureInPicture(); } catch { status.textContent = 'Picture in picture is not supported by this browser.'; } });
              document.getElementById('copy').addEventListener('click', async () => { try { await navigator.clipboard.writeText(streamUrl); status.textContent = 'Stream link copied.'; } catch { status.textContent = streamUrl; } });
              document.getElementById('share').addEventListener('click', async () => { try { if (navigator.share) await navigator.share({title:document.title, url:playerUrl}); else { await navigator.clipboard.writeText(playerUrl); status.textContent = 'Player link copied.'; } } catch {} });
              document.addEventListener('keydown', event => {
                if (event.target.matches('input,select,textarea,button') || event.altKey || event.ctrlKey || event.metaKey) return;
                const key = event.key.toLowerCase();
                if (event.code === 'Space' || key === 'k') { event.preventDefault(); video.paused ? video.play().catch(() => {}) : video.pause(); }
                else if (key === 'arrowleft' || key === 'j') seekBy(-10);
                else if (key === 'arrowright' || key === 'l') seekBy(10);
                else if (key === 'arrowup') { event.preventDefault(); video.volume = Math.min(1, video.volume + 0.05); video.muted = false; }
                else if (key === 'arrowdown') { event.preventDefault(); video.volume = Math.max(0, video.volume - 0.05); }
                else if (key === 'm') video.muted = !video.muted;
                else if (key === 'f') document.getElementById('fullscreen').click();
                else if (key === '[' || key === ']') {
                  const rates = Array.from(speedSelect.options, option => Number(option.value));
                  const currentIndex = rates.indexOf(video.playbackRate);
                  const nextIndex = Math.max(0, Math.min(rates.length - 1, currentIndex + (key === ']' ? 1 : -1)));
                  video.playbackRate = rates[nextIndex];
                  speedSelect.value = String(video.playbackRate);
                }
                else if (/^[0-9]$/.test(key) && Number.isFinite(video.duration)) {
                  video.currentTime = video.duration * Number(key) / 10;
                }
              });
              setQuality('original');
            </script>
          </body>
        </html>
        """,
        title=title,
        subject=subject,
        description=description,
        stream_url=stream_url,
        player_url=player_url,
        quality_urls=quality_urls,
        can_transcode=can_transcode,
        vlc_intent=vlc_intent,
        mx_intent=mx_intent,
    )


def _acquire_bot_lock(lock_file):
    """Acquire a process-local OS lock without a check/write race."""
    fd = os.open(lock_file, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None

    os.ftruncate(fd, 0)
    os.lseek(fd, 0, os.SEEK_SET)
    os.write(fd, str(os.getpid()).encode())
    return fd


def _release_bot_lock(fd):
    fcntl.flock(fd, fcntl.LOCK_UN)
    os.close(fd)


def start_bot_process():
    """Start the safe_repo bot.

    Guard against double-start: if another instance of the bot is already
    running (e.g. a separate Render worker using the same BOT_TOKEN), two
    Pyrogram clients would log in to the same bot and Telegram returns a
    409 Conflict, making the bot stop responding.

    NOTE: we use a lock file instead of `pgrep` because minimal Docker images
    (e.g. Render's python:3.10-slim) do not ship `pgrep`, which previously
    crashed this launcher with FileNotFoundError.
    """
    import subprocess
    import time
    import os
    global BOT_PROCESS, BOT_LAST_EXIT

    lock_file = BOT_LOCK_FILE
    lock_fd = None
    try:
        lock_fd = _acquire_bot_lock(lock_file)
        if lock_fd is None:
            print("safe_repo bot already running; not starting a duplicate.")
            return

        restart_delay = 2
        while not BOT_SHUTDOWN.is_set():
            print("Starting safe_repo bot process...")
            BOT_PROCESS = subprocess.Popen(["python3", "-m", "safe_repo"])
            while BOT_PROCESS.poll() is None and not BOT_SHUTDOWN.wait(1):
                pass

            if BOT_SHUTDOWN.is_set() and BOT_PROCESS.poll() is None:
                BOT_PROCESS.terminate()
                try:
                    BOT_PROCESS.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    BOT_PROCESS.kill()
                    BOT_PROCESS.wait()
                break

            BOT_LAST_EXIT = BOT_PROCESS.returncode
            print(f"safe_repo exited with code {BOT_LAST_EXIT}; restarting in {restart_delay}s")
            if BOT_SHUTDOWN.wait(restart_delay):
                break
            restart_delay = min(restart_delay * 2, 60)
    except Exception as e:
        print(f"safe_repo launcher error: {e}")
    finally:
        BOT_PROCESS = None
        if lock_fd is not None:
            _release_bot_lock(lock_fd)


def stop_bot_process():
    BOT_SHUTDOWN.set()
    process = BOT_PROCESS
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            shutdown_timeout = max(10, int(os.environ.get("WORKER_SHUTDOWN_TIMEOUT", "30")) + 5)
        except ValueError:
            shutdown_timeout = 35
        try:
            process.wait(timeout=shutdown_timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def stream_cleanup_loop():
    """Remove two oldest cached videos every 24 hours."""
    while True:
        try:
            cleanup_old_stream_files()
        except Exception:
            app.logger.exception("Daily stream-cache cleanup failed.")
        time.sleep(24 * 60 * 60)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))

    # Start bot process in background for all environments
    # This ensures both Flask app (health check) and bot are running
    bot_thread = threading.Thread(target=start_bot_process, daemon=True)
    bot_thread.start()
    cleanup_thread = threading.Thread(target=stream_cleanup_loop, daemon=True)
    cleanup_thread.start()

    # Determine the app URL for auto-ping
    # For Render, the URL will be provided in the RENDER_EXTERNAL_URL environment variable
    if 'RENDER_EXTERNAL_URL' in os.environ:
        APP_URL = os.environ['RENDER_EXTERNAL_URL']
        print(f"App URL: {APP_URL}")

        # Start auto-ping background task
        if AUTO_PING_ENABLED:
            ping_thread = threading.Thread(target=auto_ping, daemon=True)
            ping_thread.start()
            print(f"Auto-ping service started (interval: {AUTO_PING_INTERVAL} seconds)")

    # Always start Flask app to provide health check endpoint
    print(f"Starting Flask app on port {port}")
    try:
        app.run(host='0.0.0.0', port=port)
    finally:
        stop_bot_process()
