# Echo

Echo helps people find similar experiences and read what helped others.
Keep the experience focused on sharing a thought, seeing matching entries and reading peer advice.

Maintain shared instructions here. Keep `CLAUDE.md` as a single import of this file.
Use [README.md](README.md) for setup and [docs/PRIVACY.md](docs/PRIVACY.md) for known limitations.
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the request flow.

## Privacy invariants

- Never log request bodies or store or log IP addresses in any environment.
  Keep submitted values out of validation errors, traces, analytics and test reports.
- Raw thoughts and advice may travel to Echo only in the HTTPS request body.
  Process them in memory and discard them immediately after anonymisation.
  Never write raw text to server databases, files, caches, queues or temporary storage.
- Every thought and advice pipeline must call `backend/services/anonymiser.py` first.
  Run Qwen locally via Ollama. Stop on failure or malformed output. Never bypass this step.
- Never send raw text to an external service. NanoGPT may receive only anonymised thoughts.
  Store and display “What helped” verbatim after anonymisation. Never rewrite or summarise advice.
- Never put account IDs, email addresses, device information or other user identifiers in Elasticsearch.
  Keep ownership links in PostgreSQL. Verify ownership before deleting a thought or attaching advice.
- Limit account details to email and a bcrypt password hash. Keep credentials out of Git.
- Keep original thoughts, private history, saved advice and Future You letters encrypted on the device.
  Never upload history, bookmarks or letters. Compute personal summaries locally.
- Keep encryption keys in memory. Require sign-in after reload. Never fall back to plaintext,
  overwrite unreadable history or erase local data on session expiry.
- Clear local account data after confirmed account deletion. Shared entries remain in the index
  unless the author deletes them individually first.
- Use fictional inputs for development and tests. Local anonymisation can miss identifying details.

## Architecture and conventions

- Use strict TypeScript, Next.js App Router and Tailwind. Design for 375px first.
- Keep UI primitives in `frontend/src/components/ui/` and Echo components in `frontend/src/components/echo/`.
- Route backend calls through `frontend/src/lib/api.ts` and all raw text persistence through
  `frontend/src/lib/storage.ts`. Use `frontend/src/lib/crypto.ts` for encryption.
- Use async FastAPI routes under `/api/v1/` and Pydantic request and response models.
  Share anonymisation and ownership checks through `backend/routers/submissions.py`.
- After anonymisation, NanoGPT humanises and classifies the thought. Embed the result locally
  with MiniLM. Route all Elasticsearch operations through `backend/services/elastic.py`.
- Rank entries in the same theme by cosine similarity, exclude the submitted message and
  paginate with `search_after`. Counts represent matching entries, which may include repeat authors.

## Core experience

- Keep the breathing logo, tap-to-write interaction, processing pause and animated count reveal.
  Respect `PROCESSING_MIN_DURATION_MS` in `frontend/src/lib/constants.ts`.
- Use anonymous weekly theme counts for breathing intensity. Label demo aggregates clearly.
  Preserve drafts on failure. Never fabricate matches, activity or personal letters.
- Show safety resources above cards for risk themes. Render them locally with no tracking,
  logging or extra API requests.
- Open peer advice in a bottom sheet. Keep resolution available in Past thoughts and delayed
  reminders opt-in. Resurface saved advice and private letters when the same theme returns.

## Commands

Start in the repository root after completing the README setup.

```sh
docker compose up -d
PYTHONPATH=backend python -m pytest backend/tests
ruff check backend
cd frontend
npm run typecheck
npm run lint
npm run build
npx playwright test
```

## Git

- Stage one logical change at a time. Aim for 100–200 changed lines per commit.
- Keep oversized file deletions intact in separate commits.
- Use the configured Git author. Do not add co-author trailers.
