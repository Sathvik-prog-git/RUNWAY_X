# Deploying RUNWAY X on Render (PostgreSQL + FastAPI + React)

RUNWAY X is configured as a single **Render Blueprint** (`render.yaml`) with:
- **`runwayx-db`** — Managed PostgreSQL database (all 9 tables managed via Alembic)
- **`runwayx-api`** — FastAPI Docker web service (`alembic upgrade head` runs automatically on start)
- **`runwayx-web`** — React/Vite static site with same-origin `/api/*` rewrite so `HttpOnly` + `SameSite=Lax` session cookies work securely over HTTPS

## Step-by-Step Deployment

1. **Merge or deploy from branch `upgrade/production-foundation`** (already pushed to `https://github.com/Sathvik-prog-git/RUNWAY_X`).
2. Open **https://dashboard.render.com** → click **New +** → **Blueprint**.
3. Select repository **`Sathvik-prog-git/RUNWAY_X`** and branch **`upgrade/production-foundation`**.
4. Render automatically detects `render.yaml` and creates `runwayx-db`, `runwayx-api`, and `runwayx-web`.
5. Wait for the first deploy to finish, then double-check two URLs:
   - Copy the actual URL of **`runwayx-web`** (e.g. `https://runwayx-web.onrender.com`) and set **`ALLOWED_ORIGINS`** on **`runwayx-api`** to match it **exactly** (no trailing slash).
   - If Render gave **`runwayx-api`** a different hostname, update the `/api/*` rewrite destination on **`runwayx-web`** → **Redirects/Rewrites** to `https://<your-api-url>/api/*`.
6. Visit `https://<your-api-url>/api/health/ready` — confirm it returns:
   ```json
   { "status": "ok", "version": "0.5.0", "database": "postgresql" }
   ```
7. Open `https://<your-web-url>`, click **Create Company Account**, and start using all 11 modules!

## Notes
- **Render free Postgres** databases expire after 30 days on the free tier; upgrade to a paid plan before storing real financial records.
- **Free web services** sleep after ~15 minutes of inactivity (first request takes ~30–50s to wake).
- `SECRET_KEY` is generated automatically by Render (`generateValue: true`) and never committed to Git.
- To migrate existing local SQLite data into PostgreSQL later:
  ```bash
  python backend/scripts/migrate_sqlite_to_pg.py --sqlite backend/runway_dev.db --postgres "<RENDER_EXTERNAL_DATABASE_URL>" --dry-run
  ```
