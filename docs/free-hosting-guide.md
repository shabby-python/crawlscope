# Free hosting guide

Three free accounts, no Docker, no servers to babysit. ~15 minutes.

```
Neon (free Postgres)  ←—  Render (free backend)  ←—  Vercel (free frontend)
```

## 1. Push this repo to GitHub

Render and Vercel both deploy from a GitHub repo, so it needs to be there
first.

```bash
cd crawlscope
git add -A
git commit -m "Initial commit"
```

Then create a new repo on [github.com/new](https://github.com/new) (public
or private, either works) and follow its "push an existing repository"
instructions — something like:

```bash
git remote add origin https://github.com/<you>/crawlscope.git
git branch -M main
git push -u origin main
```

## 2. Database — Neon (free Postgres, no expiry)

1. Sign up at [neon.tech](https://neon.tech) (free tier).
2. Create a project. Copy the **connection string** it gives you — it looks
   like `postgresql://user:password@ep-xxx.neon.tech/neondb?sslmode=require`.
3. Change `postgresql://` to `postgresql+psycopg://` at the start (this
   project's SQLAlchemy setup needs the driver named explicitly). Save the
   result — you'll paste it into Render in the next step as `DATABASE_URL`.

## 3. Backend — Render (free web service)

1. Sign up at [render.com](https://render.com), connect your GitHub account.
2. **New → Web Service**, pick your `crawlscope` repo.
3. Settings:
   - **Root directory**: `backend`
   - **Runtime**: Python 3
   - **Build command**: `pip install -r requirements.txt`
   - **Start command**: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance type**: Free
4. **Environment variables** (Render's dashboard, not a file):
   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string from step 2 (with `+psycopg`) |
   | `JWT_SECRET` | run `openssl rand -hex 32` locally and paste the result |
   | `CORS_ORIGINS` | `["https://your-app.vercel.app"]` — fill in the real URL after step 4, then redeploy |
   | `LOCAL_STORAGE_PATH` | `/tmp/crawlscope-uploads` |
   | `STORAGE_BACKEND` | `local` |
5. Click **Create Web Service**. First deploy takes a few minutes (installs
   dependencies, runs migrations, starts the app). Note the URL Render gives
   you — something like `https://crawlscope-backend.onrender.com`.

**About the free tier**: Render's free web services spin down after 15
minutes of no traffic and take ~30-60 seconds to wake back up on the next
request — normal and expected for personal use, not a bug. `LOCAL_STORAGE_PATH`
pointing at `/tmp` means uploaded raw files don't survive a restart; that's
fine, since parsing already writes everything that matters into Postgres —
see `docs/known-limitations.md`.

## 4. Frontend — Vercel

1. Sign up at [vercel.com](https://vercel.com), connect GitHub.
2. **Add New → Project**, pick your `crawlscope` repo.
3. Settings:
   - **Root directory**: `frontend`
   - Framework preset: Next.js (auto-detected)
4. **Environment variable**:
   | Key | Value |
   |---|---|
   | `NEXT_PUBLIC_API_BASE_URL` | `https://crawlscope-backend.onrender.com/api/v1` (your Render URL from step 3, + `/api/v1`) |
5. **Deploy**. Vercel gives you a URL like `https://crawlscope-yourname.vercel.app`.
6. Go back to Render, update `CORS_ORIGINS` to `["https://crawlscope-yourname.vercel.app"]`
   (your real Vercel URL), and let it redeploy.

## 5. Open it

Visit your Vercel URL. It auto-signs-in (no login screen — see
`docs/known-limitations.md`) and drops you straight into project creation.
The first request after any idle period will be slow (~30-60s, Render
waking up) — that's expected on the free tier.

## If something doesn't work

- **Frontend loads but nothing happens / network errors**: check
  `CORS_ORIGINS` on Render matches your exact Vercel URL (including
  `https://`, no trailing slash), and that `NEXT_PUBLIC_API_BASE_URL` on
  Vercel matches your exact Render URL + `/api/v1`.
- **Backend won't start**: check Render's deploy logs — a common cause is
  `DATABASE_URL` missing the `+psycopg` driver suffix.
- **Uploads disappear / "file not found" after a while**: expected on
  Render's free tier ephemeral disk — see the note in step 3. Parsed data in
  Postgres is unaffected either way.
