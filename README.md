# Everafter · Family Photo Finder

A private family album that answers one question: **which photos am I in?**

Paste a Google Drive folder link once, let the app read the faces in it, then
anyone in the family takes a selfie and gets only the photos they appear in.
Warm wedding styling, mobile-first, dark mode, and a PIN on everything.

![Stack](https://img.shields.io/badge/Angular-22-6e1d2b) ![Stack](https://img.shields.io/badge/FastAPI-Python-3f6b4f) ![Faces](https://img.shields.io/badge/YuNet%20%2B%20SFace-OpenCV-b98a4e)

## What it does

- **One family PIN** — the first visit creates it; five wrong tries lock all
  logins for 15 minutes.
- **Google Drive, read-only** — originals never leave Drive. The app downloads
  each file once, makes a 1600 px preview + 400 px square-ish thumbnail, and
  extracts face signatures.
- **Selfie search** — the largest face in the selfie is compared with every
  indexed face using SFace cosine similarity.
- **Your photos / Possibly you** — two sections, with a full-screen lightbox,
  keyboard/swipe navigation, single downloads, select mode, and a streamed ZIP.
- **Resumable scans** — one photo per transaction, status `pending` /
  `processing` / `ready` / `failed`. Restarting the server resumes safely.
- **Setup control room** — service-account status + email copy, folder link,
  scan progress, failed count, face-engine status, and “delete all face data”.
- **Privacy by design** — selfies are processed in memory and never written;
  originals are streamed from Drive; face data is just 128-dim vectors.

## Screens

| Route | Screen |
| --- | --- |
| `/unlock` | PIN create / unlock |
| `/home` | Selfie or upload, scan status, how it works |
| `/results` | Matches, possibly-you, select, ZIP, lightbox |
| `/setup` | Service account, folder, scan, privacy |

## Requirements

- Python **3.11+** (built and tested on 3.14)
- Node.js **24.15+** or **22.22.3+** (required by Angular 22)
- A Google account with the photo folder in Drive

No Docker. No database server. SQLite + a cache folder.

## Run it locally

### Windows

```bat
run.bat
```

The first run creates `backend\.venv`, installs Python packages, installs the
Angular packages, builds the UI, and opens
[http://localhost:8000](http://localhost:8000). Later runs skip the build; use
`run.bat rebuild` after changing the UI.

### macOS / Linux

```bash
chmod +x run.sh
./run.sh
```

Then open [http://localhost:8000](http://localhost:8000). Use
`./run.sh rebuild` after UI changes.

### Manual start

```powershell
# terminal 1 — build the UI once (or after changes)
cd frontend
npm ci
npm run build

# terminal 2 — API + built UI
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

On macOS/Linux use `backend/.venv/bin/python`.

The server binds `0.0.0.0` so family phones on the same Wi-Fi can reach
`http://<laptop-ip>:8000`. The PIN is mandatory.

## Google Drive setup (once)

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create
   or choose a project.
2. **APIs & Services → Library → Google Drive API → Enable.**
3. **APIs & Services → Credentials → Create credentials → Service account.**
   Give it a name; no roles are needed.
4. Open the service account → **Keys → Add key → Create new key → JSON**.
   A JSON file downloads.
5. Save it as `backend/service-account.json` **or** upload it later in the
   app's Setup screen. Never commit or share this file.
6. In Google Drive, share the photo folder with the service account email
   (shown in Setup) as **Viewer**.
7. Paste the Drive folder link into Setup and press **Connect**.

Sub-folders, pagination, shared drives, and retry-with-backoff are handled by
the backend. Only JPG, JPEG, PNG, WEBP, HEIC and HEIF are scanned.

The OAuth scope is exactly:

```text
https://www.googleapis.com/auth/drive.readonly
```

## First run in the app

1. **Create the PIN** — 4 to 12 digits.
2. **Setup → Google service account** — upload the JSON. The email appears with
   a copy button.
3. **Share the folder** with that email in Drive.
4. **Setup → The family folder** — paste the link; Connect.
5. **Setup → Scan the album** — the first model download is about 39 MB
   (YuNet + SFace); they land in `backend/models/`. Leave the page open or come
   back later. Progress is persisted.
6. **Home** — take/upload a selfie and press **Find my photos**.
7. **Results** — open the lightbox, download one photo, select several, or
   download all matches as a ZIP.

## Test the face engine locally (build.md phase 1)

Before touching Drive, verify the models on a folder of real photos:

```powershell
cd backend
.\.venv\Scripts\python.exe local_test.py --folder "C:\Photos\Wedding" --probe "C:\Photos\me.jpg"
```

It prints every photo with its face count and the best cosine scores for the
probe. Exit code `0` means at least one photo crossed `MATCH_THRESHOLD`
(default `0.38`). The four bundled fixtures are a quick sanity check:

```powershell
.\.venv\Scripts\python.exe local_test.py --folder tests\fixtures --probe tests\fixtures\lena.jpg
```

Expected: `lena.jpg` ≈ `1.000` and the other identities far below `0.38`.

Phase 1’s “one person across 50 real photos” check is the same command with a
folder of 50 family photos. Tune `MATCH_THRESHOLD` / `MAYBE_THRESHOLD` in
`backend/config.py` or with environment variables if needed.

## Hosted deployment (Vercel UI + Render API)

`build.md` assumed one laptop. This build additionally supports the requested
split:

- **UI** — Vercel (static Angular), with `/api/*` proxied to the backend so the
  session cookie stays same-origin.
- **API** — Render Starter with a 1 GB persistent disk for SQLite, previews,
  models and the service-account file.

See **[deploy/DEPLOY.md](deploy/DEPLOY.md)** for the full walkthrough,
including `render.yaml`, `frontend/vercel.json`, and
`scripts/configure-backend.ps1`.

> The backend is internet-facing in this mode. Keep HTTPS on, keep
> `COOKIE_SECURE=true`, and use a real family PIN. For a purely local album,
> skip Vercel and use the run scripts — the same server serves the UI at
> `localhost:8000`.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATA_DIR` | `backend/` | Root for DB, cache and models (Render: `/var/data`) |
| `DB_PATH` | `$DATA_DIR/data.db` | SQLite file |
| `CACHE_DIR` | `$DATA_DIR/cache` | Previews and thumbnails |
| `MODELS_DIR` | `$DATA_DIR/models` | YuNet/SFace ONNX files |
| `FRONTEND_DIST` | `frontend/dist/frontend/browser` | Built Angular files |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | empty | Raw JSON in an env var (managed hosting) |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | `$DATA_DIR/service-account.json` | Key file path |
| `SESSION_SECRET` | auto in DB | Cookie signing secret; set on hosted hosts |
| `COOKIE_SECURE` | `auto` | `true` on Render, `false` only for plain-HTTP LAN |
| `MATCH_THRESHOLD` | `0.38` | “Your photos” cosine cut-off |
| `MAYBE_THRESHOLD` | `0.32` | “Possibly you” cut-off |
| `PUBLIC_BACKEND_URL` | `RENDER_EXTERNAL_URL` | Absolute origin for signed downloads |
| `MAX_SELFIE_BYTES` | `15728640` | 15 MB selfie cap |
| `ENABLE_DOCS` | `0` | Set `1` to expose `/docs` |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Local server bind |

`SESSION_SECRET` is generated once into the `settings` table if absent. On
Render, `render.yaml` generates one as an environment variable so it survives
redeploys even before the disk is attached.

## API (all except login need the session cookie)

```text
POST   /api/login                  { pin }
POST   /api/logout
GET    /api/status                 { pin_set, app, version }
GET    /api/app-state              setup, counts, scan, models, thresholds
POST   /api/setup/folder           { url }
POST   /api/setup/service-account  multipart file
DELETE /api/setup/service-account
POST   /api/scan[?retry_failed=true]
GET    /api/scan/status
POST   /api/scan/cancel
POST   /api/search                 multipart selfie -> matches, maybe, counts
GET    /api/photos/{id}/thumb
GET    /api/photos/{id}/preview
GET    /api/photos/{id}/download   -> 302 to a short-lived signed URL
POST   /api/zip                    { ids } -> signed streaming ZIP URL
POST   /api/delete-face-data
```

Errors use `{"detail":{"code":"...","message":"..."}}`. `GET /healthz` is
public for hosting health checks.

## Project layout

```text
backend/
  main.py            FastAPI routes, auth, search, media, ZIP, static Angular
  drive.py           service account, recursive listing, retries, downloads
  scan.py            background scan thread, resume, per-photo commits
  faces.py           YuNet detector + SFace 128-d embeddings
  images.py          EXIF/HEIC decode, resize, atomic preview/thumb writes
  db.py              SQLite schema, settings, photo/face helpers
  config.py          paths, thresholds, environment
  local_test.py      phase-1 local folder face test
  tests/fixtures/    Lena / Obama / Biden / Messi test images
frontend/
  src/app/           standalone Angular 22 UI
  vercel.json        /api proxy + SPA fallback
render.yaml          Render blueprint (starter + persistent disk)
deploy/DEPLOY.md     hosted deployment guide
scripts/             point the Vercel proxy at the backend
run.bat / run.sh     one-command local start
```

## Privacy and safety

- `service-account.json`, `data.db`, `cache/`, and `models/` are gitignored.
- Selfies are never written to disk; the search route processes bytes in
  memory and discards them.
- Originals are streamed from Drive. Only 1600 px previews and 400 px
  thumbnails are cached.
- Faces are stored as L2-normalised `float32` vectors (128 numbers), not crops.
- The PIN is a PBKDF2-HMAC-SHA256 hash (600,000 iterations). Sessions are
  signed HTTP-only cookies.
- Downloads use 15-minute HMAC-signed URLs; ZIPs stream with backpressure.
- **Delete all face data** in Setup clears the index, previews and thumbnails.
  Drive originals are untouched.

For a LAN-only album, keep the server on your home network and do not port
forward. For the hosted build, the PIN is the front door — use a strong one and
keep the two host dashboards private.

## Troubleshooting

**“The Angular UI is not built yet.”**
Run `run.bat rebuild` / `./run.sh rebuild`, or `npm run build` in `frontend/`.

**“Add the Google service account JSON before choosing a folder.”**
Upload the JSON in Setup. If `GOOGLE_SERVICE_ACCOUNT_JSON` is set in the host,
the upload is intentionally disabled; manage the key there.

**“The caller does not have permission.”**
The Drive folder is not shared with the service-account email, or the email
was copied with a typo. Share as Viewer and retry Connect.

**Scan says a photo failed.**
Open Setup → failed count; hover/expand isn't available yet, but the backend
log has the reason. Common causes: corrupt HEIC, a Drive permission change, or
a remote file over 120 MB. Press **Retry failed** after fixing it.

**Search finds no face.**
Use a clear, front-facing selfie in soft light. The largest face must be at
least 56×56 px in the 1600 px preview.

**First model download fails.**
Check outbound HTTPS to GitHub. The backend retries three times and falls back
to `media.githubusercontent.com`. Set `MODELS_DIR` to a writable path.

**Phones on Wi-Fi cannot connect.**
Allow Python through the Windows firewall for private networks, use the
laptop's LAN IP (not `localhost`), and keep both devices on the same Wi-Fi.

**Vercel shows 404 for `/results`.**
Confirm the SPA fallback rewrite in `frontend/vercel.json` is present and the
Vercel Root Directory is `frontend`.

**Cookie does not stick behind the Vercel proxy.**
Use the Vercel URL for the app (not the Render URL directly). The API rewrite
must be same-origin; do not call the backend cross-origin from Angular.

## Differences from the original `build.md`

- Hosted split (Vercel + Render) was explicitly requested; `build.md` assumed
  a single laptop. The local mode still matches the original one-URL design.
- Added service-account upload, setup status, model health, resumable scans,
  signed direct downloads, and a local folder test script.
- The UI is branded **Everafter**; the API and database keep the generic
  Family Photo Finder names.

## License

Private family project. Use it for people you love.
