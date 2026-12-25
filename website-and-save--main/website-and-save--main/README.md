<h1 align="center">
  <b>Save restricted Content Safe Bot master-V3 branch</b> | Summer Release V2
</h1>


Contact: [Telegram](https://t.me/safe_repo_bot)

---

## ABOUT THIS BRANCH
This branch uses Pyrogram V2. A user session login is required for Telegram message-link cloning; direct media and YouTube website-link generation do not require `/login`.

---
## Commands

- **`start`**: Launch the application.
- **`myplan`**: View your personalized plan.
- **`add`**: Add a new item or entry.
- **`rem`**: Remove an existing item.
- **`gcast`**: Broadcast a message or notification.
- **`stats`**: Display statistics and insights.
- **`speedtest`**: Run a network speed test.
- **`settings`**: Access and modify your settings.
- **`yt`**: Add a YouTube link to the public website as an official embed, or search videos.

The bot owner can use `/yt <YouTube video link>` or send a YouTube video URL directly to the
bot in a private chat to add it to the website and get its player URL. Generated media and
YouTube links are published immediately. Admins can organize them into folders and edit their
descriptions from `/admin/dashboard`. The page embeds the original YouTube player: playback
still uses YouTube, and the bot does not download or
re-upload the video. YouTube playback speeds depend on the official player;
site-hosted videos in the website player support speeds up to 4×, 10-second skip controls, and
mobile media-session seek controls where the browser supports them. To search by keywords, set a
YouTube Data API v3 key in the `YOUTUBE_API_KEY` deployment environment variable.
Direct media links use the website cache up to `MAX_STREAM_FILE_SIZE_MB` (default 5000 MB);
the default Railway website URL is `https://radheyojha9.up.railway.app`.
Set `WEBSITE_URL` or `PUBLIC_BASE_URL` to your full public HTTPS URL when it changes; do not add
`:8080` to the public address. On Railway, set `PUBLIC_BASE_URL` on the service that runs the bot
as well as the website if they are separate services, then redeploy. The Flask server uses
Railway's `PORT` value and defaults to port
`8080` when it is not supplied. The Docker image defaults to `PORT=8080`,
`STREAM_DATA_DIR=/app/data`, `STREAM_STORAGE_LIMIT_MB=250`, and the public Railway URL above.
The daily cleanup removes the two oldest cached videos. New videos automatically evict older
cached videos when required to stay within the 250 MB limit. Attach a persistent Railway volume
at `/app/data` so cached videos and catalog metadata survive container restarts. Newly generated
website links remain valid for 24 hours; the cached video file stays on the website storage.
Cached media files are stored separately
from their JSON catalog records. If downloading or caching fails, the bot tries posting to the
public stream channel; set `STREAM_CHANNEL_ID` to that channel's numeric ID if it differs from the
default. The bot must be a channel administrator with permission to post there. The username on
generated Telegram links is read from the resolved channel, so links do not depend on a stale
hard-coded username. Duplicate uploads return their existing link instead of adding another catalog
item.

For Railway persistent storage, mount the volume at `/app/data` and set
`STREAM_DATA_DIR=/app/data`. The app stores `stream_catalog.json` and `stream_links.txt` as
separate persistent records, and cached media files under `/app/data/uploads/`; missing folders
are created automatically. Existing files in the old `stream_cache/` location are copied to
`uploads/` without deleting or overwriting either copy. Explicit `STREAM_CATALOG_FILE`,
`STREAM_LINKS_FILE`, or `STREAM_CACHE_DIR` values still take precedence.

The default storage quota is `STREAM_STORAGE_LIMIT_MB=500`; new local cache copies that would
exceed it are refused, while the bot can still try its Telegram-channel fallback. The admin
dashboard reports volume usage and warns at `STREAM_STORAGE_WARNING_PERCENT=80`. Remove
unneeded media or raise the limit only when the Railway volume has enough capacity. Set
`STUDY_ADMIN_USERNAME`, a strong `STUDY_ADMIN_PASSWORD`, and a persistent random
`FLASK_SECRET_KEY` in the deployment environment before enabling the admin dashboard, then use
the Admin Login popup or visit `/admin/login`. Admin login is disabled when its username,
password, or Flask secret key is missing; the app
does not ship with default credentials. Set these three variables on the Railway service running
the website, then redeploy. Newly generated links appear on the website immediately; use the
admin media library to edit their details and assign folders.

## Background processing and Railway

Single Telegram links, direct media, and `/batch` submissions are accepted into a persistent
download-task queue. Download jobs and media uploads use separate workers. Their concurrency is
controlled with `DOWNLOAD_CONCURRENCY` and `UPLOAD_CONCURRENCY`; these default to `10` and `5`
and should be adjusted gradually against the Railway plan and Telegram rate limits. Submission is not
limited per user, but queue capacity is ultimately limited by the attached disk/MongoDB quota and
Telegram API limits.

Recoverable network/timeout/server errors are retried with exponential backoff. Configure the
retry count with `TASK_MAX_RETRIES` (default `3`) and the initial delay with
`TASK_RETRY_DELAY_SECONDS` (default `2`). Use `/stop` to immediately cancel all queued, active,
and in-flight tasks for the current user; `/cancel` keeps its existing batch-only behavior.

Set `MONGODB_URI` (or the legacy `MONGO_DB`) to use the pooled MongoDB task queue. The pool size
is controlled by `MONGO_MAX_POOL_SIZE`. If the URI is absent or MongoDB cannot be reached at
startup, the worker logs the problem and uses SQLite at `TASK_QUEUE_DB`; existing JSON user,
session, and plan files are not migrated or rewritten. For recovery across Railway deployments, attach a persistent volume at `/app/data` and set
`TASK_QUEUE_DB=/app/data/background_tasks.sqlite3`. With `STREAM_DATA_DIR=/app/data`, media files
and public catalog links are stored on that volume by default. Copy existing catalog/cache files
to the volume before changing storage paths; the bot cannot recover data that Railway has already
discarded.

The Railway deployment uses the repository-root `railway.json` and `Dockerfile` (the application
source remains in `website-and-save--main/website-and-save--main/`) and checks `/health`.
The health endpoint returns success only while both the website process and bot subprocess are
running. The bot subprocess is restarted with backoff after an unexpected exit; SIGTERM drains
workers for `WORKER_SHUTDOWN_TIMEOUT` seconds before pending jobs are left for recovery. Keep one
Railway replica with either queue backend; the startup recovery step reclaims tasks marked as
running. MongoDB provides pooled storage and atomic task claims, but Telegram side effects are
at-least-once: a process crash immediately after Telegram accepts an upload and before its
completion/checkpoint is persisted can cause that one item to be retried.

For `/batch`, `YES` asks for a destination and verifies that the bot is an admin in a
group/supergroup or has channel posting permission, then asks for confirmation. Cloned media is
sent to that destination; batch processing does not generate website-player links. `NO` uses the
user's saved destination, then `DEFAULT_DESTINATION_ID` if set; otherwise it preserves the prior
behavior and uses the user's private chat if no destination was saved. Set `DEFAULT_DESTINATION_ID`
to a supergroup ID to make that the deployment-wide default.
For forum supergroups, the bot lists available topics and asks which one to use when the supplied
link does not identify a topic; a topic ID/link is routed to that topic and is also used as the
website library folder. Reply `main` to explicitly choose the General chat. The bot needs access
to the supergroup's topics and permission to post there.

To show an actual animated Telegram sticker beneath each transfer progress message, set
reply to an animated sticker you sent to the bot with `/setprogresssticker`. The owner-only
command saves the `file_id` Telegram assigned to this bot, so you do not need to find or copy an
ID yourself. Use `/setprogresssticker off` to disable it. The selected ID is persisted at
`PROGRESS_STICKER_CONFIG` (default `./data/progress_sticker.json`); mount a Railway volume at
`/app/data` and set `PROGRESS_STICKER_CONFIG=/app/data/progress_sticker.json` to keep it through
deployments. Alternatively, set `PROGRESS_STICKER_FILE_ID` manually. Unicode emoji in the
progress text remain as a fallback. The sticker is sent once per transfer and deleted when the
transfer reaches 100%. All runtime variables are listed in `.env.example`; never commit real
tokens or connection strings.

Use `/archive` to copy a video you sent to the bot into your configured study group (reply to
the video with `/archive`), or `/archive <creator-provided direct HTTPS video-file URL>` to
fetch and upload an authorized video. Configure the destination with **Settings → Set Chat ID**
and make sure the bot can post in that group or channel. During `/batch`, you can choose a
group, supergroup, channel, or forum topic as the destination; add the bot with posting
permission and provide a topic message link when targeting a forum topic. YouTube watch links
are not direct file URLs; for your own uploads, download the file through YouTube Studio before
sending it to the bot.

## Features:

- Able to extarct the content the from private or public entities/channels/group
- direct rename and forward to channel/group/users
- Custome caption/thumbnail
- Automatically generate compact video thumbnails when no custom thumbnail is set
- Twelve progress-bar themes and 40 rotating emoji icons for each transfer, plus a separate
  animated progress display while generating website links
- Allow two concurrent media transfers to reduce waiting during parallel jobs
- auto default thumbnail removal from videos
- Deleting/Replacing words from file name and caption
- Easy to use and deploy
- auto pin messages(if they are pinned)
- login via phone number

## Deploying Guide - [SAFE REPO](https://t.me/safe_repo)

### How to get required vars
 
- API_ID and API_HASH from [telegram.org](https://my.telegram.org/auth)
- BOT_TOKEN: @Botfather on telegram
- OWNER_ID : Go to @missrose_bot on telegram and send `/info` to know your ID
- CHANNEL_ID : This will be used as Force Subscribe channel
- LOG_GROUP: Create a Group or Channel add you bot there and forward any message of that channel/group to @userinfobot to know the ID of you channel/group
- MONGO_DB: It is recommended to use your mongoDB to avoid session hacks and all
Note : You must make bot admin in both channels

### Deploy on `VPS`

Easy Method:
- Fork repo
- Go to ```config.py``` as below
- Fill variables inside the double quoted commas `""`  
- Now run following commands one by one...
```
sudo apt update
sudo apt install ffmpeg git python3-pip
git clone your_repo_link
cd you_repo_name
pip3 install -r requirements.txt
python3 -m safe_repo
```

- if you want bot to be running in background then enter `screen -S safe_repo_bot` before `python3 -m safe_repo` 
- after `python3 -m safe_repo`, click `ctrl+A`, `ctrl+D`
- if you want to stop bot, then enter `screen -r safe_repo_bot` and to kill screen enter `screen -S safe_repo_bot -X quit`.


## Deploy your bot on `heroku`
- Star the repo, and fork it in desktop mode
- Click on  [![Deploy](https://www.herokucdn.com/deploy/button.svg)](https://heroku.com/deploy)
- Fill your values and click deploy ✅

## Deploy on Render
- Fork and star the repo
- edit `config.py` same as guided for VPS deployment (you can edit on render also by filling enviroment variables)
- Go to render.com and singup/signin
- create new web service and select free plan
- connect github and your repository
- Click Deploy
- Done ✅


## Koyeb Deployment

- Fork and star the repo
- edit `config.py` same as guided for VPS deployment (you can edit on koyeb also by filling enviroment variables)
- Go to koyeb.com and singup/signin
- create new web service make sure you must choose build type `Dokerfile` because in Koyeb as a default it is checked to `buildpacks` so you have to change that.
- connect github and your repository
- Click Deploy
- Done ✅

## Terms of USE / Modification 
Visit [Terms](https://github.com/safe-repo/Save-Restricted-Content-Safe-Bot/blob/master/TERMS_OF_USE.md) and accept the guidelines.

# Updates
## Update: 16 Aug 2024

- Added `/logout` command to delete the session files from `mongodb` and `local memory`
- Fixed premium membership auto expiration (after subscription ends).
 
## Update: 7 JULY 2024

- Added `/login` method via phone number
- Added auto pinning of messages
- fixed float division by zero
- Session saving permanently
- Fixed old bugs
- Added /add and /remove along with parameters of `user_id` and `time` for the period of premium subscription.
- All old features along with `button` handler

## Important Note

**Note**: Changing the terms and commands doesn't magically make you a developer. Real development involves understanding the code, writing new functionalities, and debugging issues, not just renaming things. If only it were that easy!

## Contributers
My group members contact... Join @safe_repo to know them.

Thanks!
