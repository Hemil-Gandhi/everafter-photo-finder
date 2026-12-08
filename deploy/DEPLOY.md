# Deployment

Two pieces, both free-ish to start:

| Piece | Host | What it does |
| --- | --- | --- |
| API + database + face index | Render (Starter + 1 GB disk) | FastAPI, SQLite, models, Drive access |
| UI | Vercel (Hobby) | Angular build + `/api/*` proxy |

The Vercel rewrite makes the API same-origin, so the session cookie works
without CORS and the PIN stays private to the browser.

## 1. Backend on Render

1. Push this folder to GitHub (see the main README if you have not yet).
2. In Render: **New → Blueprint**, pick the repo. Render reads `render.yaml`.
3. Keep the **Starter** plan. A persistent disk is required for SQLite and
   the cache; the free plan cannot attach one.
4. Deploy and wait for the health check. Copy the service URL, e.g.
   `https://everafter-api.onrender.com`.
5. Open the app's Setup screen, add a Google service account JSON, and connect
   the Drive folder. A restart keeps all of it because `DATA_DIR=/var/data`.

Do not add `GOOGLE_SERVICE_ACCOUNT_JSON` unless you want the key in Render's
environment instead of uploading it in Setup. If you do, the UI refuses to
upload or remove a key and tells you to manage it in Render.

### Custom domain

If you attach a custom domain, set `PUBLIC_BACKEND_URL` to that exact origin
(for example `https://photos-api.example.com`). This is only used for the
direct original/ZIP download URLs. Render's `RENDER_EXTERNAL_URL` covers the
default URL automatically.

## 2. Point the UI at the backend

From the repository root, run one of:

```powershell
# Windows
.\scripts\configure-backend.ps1 -Url https://everafter-api.onrender.com
```

```bash
# macOS / Linux
./scripts/configure-backend.sh https://everafter-api.onrender.com
```

This edits `frontend/vercel.json`. Review the change, then commit it.

## 3. UI on Vercel

### Dashboard

1. **Add New → Project**, import the repository.
2. Set **Root Directory** to `frontend`.
3. Framework preset: **Angular**. Build command `npm run build`, output
   directory `dist/frontend/browser` (already in `vercel.json`).
4. Deploy. Vercel gives you a `*.vercel.app` URL.
5. Open it, create the family PIN, then finish Setup.

### CLI (alternative)

```bash
npm i -g vercel
cd frontend
vercel login
vercel --prod
```

The CLI uses the same `frontend/vercel.json`.

## 4. First run on the hosted app

1. Open the Vercel URL on a phone.
2. Create a 4–12 digit family PIN. It is stored as a PBKDF2 hash, never plain.
3. Upload the service-account JSON (or use the Render env var).
4. Copy the service-account email, share the Drive folder with it as
   **Viewer**, paste the folder link, and press **Connect**.
5. Press **Scan the album** and keep Setup open while it works. It is safe to
   close the tab; the scan runs in the background and resumes after a restart.
6. When photos are ready, go Home and search with a selfie.

## Notes and limits

- **Selfies are compressed in the browser** to at most 1600 px / ~2.5 MB
  before upload, which keeps them under Vercel's request-body limit. HEIC files
  that the browser cannot decode are sent unchanged; those can be larger.
- **Direct downloads** (single original and ZIP) use short-lived signed URLs to
  the Render backend, avoiding Vercel's response-size limits. They expire after
  15 minutes and work without the session cookie.
- **Render Starter** stays awake. Render's free web services sleep after
  inactivity and do not support disks, so they are not suitable for the scan
  index.
- **Never paste the service-account JSON into chat, a commit, or an issue.**
  Upload it through Setup (or enter it in the host's secret manager).
- The backend is reachable on the internet, protected by the family PIN and
  HTTP-only cookie. Use HTTPS on both hosts. Do not weaken `COOKIE_SECURE`.
- Vercel Hobby has a 100 GB/month bandwidth allowance. Previews are 1600 px
  JPEGs; for a large family album, upgrade or move the UI to the same Render
  service later (the backend already serves the built Angular files).
