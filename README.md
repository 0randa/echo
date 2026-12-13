# Echo

Echo helps people find shared experiences around a difficult thought. Built for UNIHACK 2026, this fork focuses on one interaction.

**Share a thought → see how often the theme comes up → read what helped someone else.**

Tap the breathing logo and write a thought. After a short pause, Echo reveals a count and a list of related entries, ordered by similarity. Tap a highlighted card to read the author's advice. The count measures entries in the same theme, so one person may contribute more than once.

From **Past thoughts**, mark an entry resolved and share what helped. Save a private letter for the next time the theme returns, or bookmark useful advice. Higher-risk themes show support resources on the device.

## Run locally

Use Docker Compose v2. From the repository root, copy the example if you haven't configured Echo yet.

```sh
cp -n .env.example .env
```

Set `NANOGPT_API_KEY` and a unique `JWT_SECRET` in `.env`. For local Compose, use `ELASTIC_HOST=http://elasticsearch:9200` and leave the Elastic Cloud ID and API key empty.

```sh
docker compose -f infra/docker-compose.yml up -d
docker compose -f infra/docker-compose.yml ps
docker compose -f infra/docker-compose.yml exec ollama ollama list
```

Wait for `qwen3.5:0.8b` to finish downloading. Open [Echo](http://localhost:3000), create an account and try a fictional example. [API documentation](http://localhost:8000/docs) is available locally.

To demonstrate matching on an empty **development** index, optionally run the following command. Seeded entries are synthetic and contribute to counts.

```sh
docker compose -f infra/docker-compose.yml exec backend python seed_elastic.py
```

Use synthetic data for local HTTP development. Deploy behind HTTPS, keep Ollama and the databases private, and disable request-body and IP logging at the proxy. The [Android workflow](frontend/README.md) needs an HTTPS API URL ending in `/api/v1`.

## How it works

| Stage | Responsibility |
| --- | --- |
| Next.js and React | Breathing animation, count reveal, paginated cards and encrypted local history |
| FastAPI and local Ollama | Process identifying details before sharing text. Invalid model output stops the request |
| NanoGPT | Rewrite the processed thought and classify its theme. Peer advice skips rewriting |
| Elasticsearch | Rank same-theme entries by cosine similarity to a local MiniLM embedding, exclude the submitted message and paginate with `search_after` |
| PostgreSQL | Store accounts and ownership links for deleting thoughts and sharing advice |

Weekly aggregates drive the breathing animation. The home screen labels demo aggregates when the index has no weekly data. Failed submissions leave the draft open for retry.

### Privacy and limits

- The browser sends the submission to Echo for processing. Original text is saved only in encrypted browser history. A reload requires signing in again to derive the key. Clearing site data removes local history, letters and bookmarks.
- The local model can miss identifying details. Leave out personal information. Echo is a prototype for peer support.
- Search documents omit account IDs. The account database links accounts to message IDs and themes. Access to both stores could connect a person to a shared entry.
- Delete individual entries before deleting an account to remove shared content. Account deletion clears ownership links and local data on this device. Previously shared entries remain in the index.

## Checks

Run from the repository root with Python 3.11, the [backend dependencies](backend/requirements.txt) and Node.js 22 installed.

```sh
PYTHONPATH=backend python -m pytest backend/tests
ruff check backend
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
npx playwright install chromium
npx playwright test
```

The default backend suite uses SQLite and mocked services. Playwright exercises mobile and desktop against mocked API responses. See the [review](docs/REVIEW.md) for the changes and remaining risks. The original hackathon specifications and pitch in `docs/` describe the broader prototype.
