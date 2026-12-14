# Echo

Echo helps people find shared experiences around a difficult thought. Built for UNIHACK 2026, this fork focuses on one interaction.

**Share a thought → see how often the theme comes up → read what helped someone else.**

<p>
  <img src="docs/images/home.png" width="30%" alt="Breathing logo with a prompt to share a thought">
  <img src="docs/images/matches.png" width="30%" alt="Two matching entries about switching off after work">
  <img src="docs/images/advice.png" width="30%" alt="Peer advice about writing down tomorrow’s first task">
</p>

*Mobile walkthrough with fictional entries and sample counts.*

Tap the breathing logo and write a thought. After a short pause, Echo reveals a count and a list of related entries, ordered by similarity. Tap a highlighted card to read the author's advice. The count measures entries in the same theme, so one person may contribute more than once.

Local anonymisation can miss identifying details. Use fictional examples. Delete individual shared entries before deleting your account if you want them removed.

From **Past thoughts**, mark an entry resolved and share what helped. Bookmark useful advice. Letters saved earlier stay readable on the device, but new letters can no longer be written. Higher-risk themes show support resources on the device.

[Architecture](docs/ARCHITECTURE.md) · [Privacy and limitations](docs/PRIVACY.md)

## Run locally

Use Docker Compose v2. From the repository root, copy the example if you haven't configured Echo yet.

```sh
cp -n .env.example .env
```

Set a unique `JWT_SECRET` in `.env`. Use `ELASTIC_HOST=http://elasticsearch:9200` and leave the Elastic Cloud ID and API key empty.

For a development run without paid requests, set these two values in `.env`. The local mock always returns the same fictional work-stress example. Qwen still runs first, and the app still uses real embeddings and search. Use a disposable index for these tests.

```dotenv
NANOGPT_BASE_URL=http://127.0.0.1:18081/v1
NANOGPT_API_KEY=local-mock
```

Start the mock inside the backend container each time the container starts.

```sh
docker compose up -d
docker compose exec -d backend python -m scripts.mock_nanogpt
docker compose ps
docker compose exec ollama ollama list
```

For live classification, remove the base URL override, supply your own NanoGPT key and skip the mock command. Live requests can incur charges.

Wait for `qwen3.5:0.8b` to finish downloading. Open [Echo](http://localhost:3000), create an account and try a fictional example. [API documentation](http://localhost:8000/docs) is available locally.

To try matching on an empty **development** index, preview the synthetic data with the first command. The second imports 48 thoughts and 24 pieces of advice. Seeded thoughts count towards matches.

```sh
docker compose exec backend python -m scripts.seed_elastic --dry-run
docker compose exec backend python -m scripts.seed_elastic
```

Stop the stack with `docker compose down`. Named volumes retain the data.

Use synthetic data for local HTTP development. Deploy behind HTTPS, keep Ollama and the databases private, and disable request-body and IP logging at the proxy.

For frontend development outside Docker, stop the Compose frontend and run `npm ci` followed by `npm run dev` in `frontend/`. Vite serves Echo at `http://localhost:3000` and proxies `/api/v1` to `http://localhost:8000`. Set `BACKEND_URL` in `frontend/.env.local` to change that target. Keep the same browser origin to retain access to encrypted history.

For static hosting, run `npm run build` and serve `frontend/dist/`. Route `/api/v1` to FastAPI or set the public `VITE_API_URL` before building (formerly `NEXT_PUBLIC_API_URL`). Never put secrets in `VITE_*` variables. The frontend Docker image serves the build on port 3000 with Caddy and defaults to `BACKEND_URL=http://backend:8000`. Terminate HTTPS at the host.

## Backend development

Install [uv](https://docs.astral.sh/uv/getting-started/installation/). From the repository root, run the following commands to create `backend/.venv` with Python 3.11 and check the backend.

```sh
cd backend
uv sync
uv run pytest
uv run ruff check .
uv run python -m scripts.seed_elastic --dry-run
```

Keep [pyproject.toml](backend/pyproject.toml) and [uv.lock](backend/uv.lock) together when changing dependencies. CI checks the lockfile. Docker installs only runtime dependencies into `/opt/venv` so mounting the source tree keeps the container environment intact.

To run FastAPI outside Docker, stop the Compose backend and export your development settings in the shell. Use host-accessible URLs for PostgreSQL, Ollama and Elasticsearch. The root `.env` is supplied by Compose. Run the following command from `backend/`.

```sh
uv run uvicorn main:app --reload --no-access-log
```

## Frontend checks

Stop the Compose frontend to free port 3000 for Playwright. Start from the repository root with Node.js 22.12 or newer in the 22.x series.

```sh
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
npx playwright install chromium
npx playwright test
```

To test the production bundle after `npm run build`, use `TEST_BUILD=1 npx playwright test`.

The default backend suite uses SQLite and mocked services. Playwright exercises mobile and desktop against mocked API responses.
