# build.md: Family Photo Finder (UI app)

> For an AI coding agent. Build phase by phase and do not move on until "Done when" passes.

## 1. Goal

A good-looking web app for personal and family use. The user pastes a Google Drive folder link once.
Anyone in the family then uploads or takes a selfie and sees only the photos they appear in.

Runs on one laptop. No cloud hosting, no MongoDB, no Cloudflare, no selling.

## 2. Stack

| Part             | Choice                                                          |
| ---------------- | --------------------------------------------------------------- |
| UI               | Angular (standalone components), Angular Material, mobile-first |
| Backend          | Python, FastAPI                                                 |
| Face detection   | OpenCV `FaceDetectorYN` with YuNet (pretrained)                 |
| Face recognition | OpenCV `FaceRecognizerSF` with SFace (pretrained, 128-d)        |
| Storage          | SQLite + a `cache/` folder for thumbnails and previews          |
| Photos           | Google Drive API v3, read-only, service account                 |

No model training is needed. Both models are already trained.

Models (download at first start if missing, into `backend/models/`):

- https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx
- https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx

## 3. Layout

```
backend/   main.py, drive.py, faces.py, db.py, requirements.txt
           service-account.json   (added by the user, never committed)
           models/  cache/  data.db
frontend/  Angular app
run.bat, run.sh, README.md, .gitignore
```

FastAPI serves the built Angular files, so there is one server and one URL: `http://localhost:8000`.

## 4. Google Drive setup (user does this once; put it in the README)

1. In Google Cloud Console, enable **Google Drive API**.
2. Create a service account, then Keys > Add key > JSON.
3. Save the file as `backend/service-account.json`. Never share or paste its contents anywhere.
4. In Google Drive, share the photo folder with the service account email as **Viewer**.
5. Paste the folder link in the app's Setup screen.

Scope: `https://www.googleapis.com/auth/drive.readonly`.
Handle sub-folders, pagination, shared drives, non-image files, and retry with backoff.

## 5. Database

```
settings(key, value)                      -- folder_id, pin_hash
photos(id, drive_id UNIQUE, name, md5, status, error)
faces(id, photo_id, embedding BLOB)       -- float32, normalised
```

## 6. Scanning

Runs in a background thread so the UI stays usable.

1. List the Drive folder and add new or changed files (compare `md5`). Remove deleted ones.
2. For each: download, fix EXIF rotation, resize long edge to 1600 px.
3. Detect faces, align, embed, L2-normalise, save.
4. Save a 400 px thumbnail and 1600 px preview in `cache/`. Do not keep originals.
5. Commit after every photo, so a restart resumes. A bad file is marked `failed` and skipped.

Support JPG, PNG, WEBP and HEIC (`pillow-heif`).

## 7. Matching

1. Take the largest face in the selfie. No face: ask for a retake.
2. Cosine similarity against all faces (NumPy). Keep the best score per photo.
3. `score >= 0.38`: "Your photos". `0.32 to 0.38`: "Might be you".
4. Never save the selfie to disk.

Keep both numbers in one config file.

## 8. API

```
POST /api/login            { pin }
POST /api/setup/folder     { url }
POST /api/scan
GET  /api/scan/status      { total, done, failed, running }
POST /api/search           multipart selfie -> { matches, maybe }
GET  /api/photos/{id}/thumb | /preview | /original   (original streams from Drive)
POST /api/zip              { ids }
```

Every route except login needs the session cookie.

## 9. UI

Warm wedding feel: off-white background, deep maroon accent, serif headings, rounded cards, dark mode.

1. **PIN screen:** one input. First visit sets the PIN.
2. **Setup:** shows the service account email with a copy button, folder link input, "Scan photos", progress bar, failed count.
3. **Home:** large "Take a selfie" and "Upload photo" buttons, with a preview and "Find my photos".
4. **Searching:** animated loader.
5. **Results:** photo count, responsive masonry grid, "Might be you" section, select mode, "Download selected / all".
6. **Lightbox:** swipe, arrow keys, download original, share.
7. **Empty and error states:** no face, no match, scan not finished, Drive not shared.

For the camera use `<input type="file" accept="image/*" capture="user">`. It works on phones over home Wi-Fi without HTTPS.

## 10. Safety

- Bind to `0.0.0.0` for family phones; PIN required, 5 wrong tries locks for 15 minutes.
- Home Wi-Fi only. Never expose it to the internet.
- `.gitignore`: `service-account.json`, `data.db`, `cache/`, `models/`.
- A "Delete all face data" button in Setup.

## 11. Phases

| #   | Build                                       | Done when                                                |
| --- | ------------------------------------------- | -------------------------------------------------------- |
| 1   | `faces.py` + test script on a local folder  | Finds one person across 50 real photos                   |
| 2   | Drive listing, download, scan, SQLite       | A shared folder scans and resumes after restart          |
| 3   | FastAPI routes                              | Search works from the `/docs` page (before PIN is added) |
| 4   | Angular UI                                  | Full flow works on laptop and phone                      |
| 5   | PIN, zip, error states, run scripts, README | Fresh unzip to working app by following the README       |

## Rules for the agent

- Keep it small: no Docker, no extra services.
- Pin library versions that install on the current Python, and check current docs first.
- `run.bat` / `run.sh` install everything, build the UI if needed and start the server (needs Python and Node.js).
- After each phase, say how to test it.
