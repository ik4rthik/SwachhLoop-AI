# Supabase Setup

Supabase keeps the live site's data and photos, so they survive restarts and new
deployments. Local development needs none of this: it uses SQLite and the `uploads/` folder.

## 1. Create the project

1. On [supabase.com](https://supabase.com), create a free project in the region closest to
   your Render backend.
2. Save the database password in a password manager. Supabase does not show it again.
   Letters and digits only are easiest; other characters must be percent-encoded in step 2.

## 2. Collect three values

| Value | Where in the Supabase dashboard |
|-------|--------------------------------|
| `DATABASE_URL` | **Connect** → **Direct** → **Session pooler**. Replace `[YOUR-DATABASE-PASSWORD]`, brackets included |
| `SUPABASE_URL` | **Connect**, or Settings → API Keys: `https://<project>.supabase.co` |
| `SUPABASE_SECRET_KEY` | **Settings → API Keys** → secret key, starting with `sb_secret_` |

The secret key and `DATABASE_URL` give full access to all data. Put them only in Render's
environment settings, never in GitHub, a chat or the frontend service.

## 3. Add them to the Render backend

Add the three values above, plus `STORAGE_BACKEND=supabase`, and the settings listed under
*Deployment Settings* in the README. Save, and let Render deploy.

On start the backend creates the tables and a private bucket named `waste-photos`.

## 4. Check it

1. Sign in as the bootstrap administrator. System health shows **Photo Storage: Supabase (private)**.
2. Submit a report with a photo, restart the backend on Render, and open the report again.

If the backend does not start, the last lines of its Render log name the setting to fix.

## How it is protected

- The bucket is private. Only the backend reads it, and it gives out links that expire.
  The backend refuses to start if the bucket is public.
- Supabase's own web API cannot read the tables: its `anon` and `authenticated` roles have
  no permissions, and row level security is on. This is applied again on every start.
- `SUPABASE_SECRET_KEY` bypasses those rules. If it leaks, replace it in the dashboard.

## Limits of the free plan

Checked in December 2026; see [supabase.com/pricing](https://supabase.com/pricing).

- 500 MB of data, 1 GB of photos and 5 GB of downloads a month.
- **The project pauses after about a week with little activity.** Supabase emails a warning
  first, and it can be resumed from the dashboard. Use the app before a demonstration.
- No daily backups. Export anything important yourself.

## Changing the tables later

After editing a model:

```bash
alembic revision --autogenerate --rev-id 0004 -m "what changed"
```

Read the generated file in `backend/db/migrations/versions/`, run the tests and commit it.
The backend applies it at the next start.

To run the tests on PostgreSQL, set `TEST_POSTGRES_URL` to an **empty, disposable** database.
Never use the live one: the tests delete its tables.
