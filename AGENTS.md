# Echo

Echo helps people find similar experiences and read what helped others.
Keep the experience focused on sharing a thought, seeing matching entries and reading peer advice.

## How to write code here

Write code a final-year CS student or intern could explain to a teammate after one read.
Take the **path of least resistance** that meets the requirement and keeps user data safe.
A straightforward working solution is enough. Optimise when there's a measured problem.

- Start with the code already handling the behaviour. Reuse existing functions and types.
- Prefer plain functions, familiar data structures, descriptive names and early returns.
  Use a loop with a named result when a chain of transformations gets hard to follow.
- Keep related steps together. A longer function is fine when it reads clearly from top to bottom.
  Extract a helper when it makes a repeated rule or a tricky step easier to understand.
- Skip speculative options, extra layers and new dependencies unless they solve a current problem.
  A little duplication is fine when two cases have different rules.
- Validate external inputs. Handle failures where you can recover or explain what happened.
  Never hide a failed save, report an outage as zero matches or weaken tests to pass CI.
- Match the surrounding style. Keep refactors focused and preserve existing behaviour and UI.

## Documentation

- Give public Python functions and classes short docstrings. Use JSDoc for exported TypeScript
  helpers, hooks and components. Start with what the caller needs to know.
- Explain unusual inputs, return values, side effects and errors when the signature leaves them unclear.
  For example, a history reader should explain why decryption failure must leave the stored data intact.
- Comment the reason behind privacy checks, workarounds and non-obvious decisions. Avoid narrating
  assignments or repeating types. Update nearby comments when changing behaviour.
- Keep setup in [README.md](README.md), request flow in [architecture](docs/ARCHITECTURE.md)
  and data handling in [privacy](docs/PRIVACY.md). Update the affected section alongside the code.
- Maintain shared instructions here. Keep `CLAUDE.md` as a single import of this file.

## Working on features

- Check `git status --short` first. Leave unrelated changes alone.
- Work on one feature at a time. For a larger change, outline small steps that each build and pass tests.
- Run focused tests first and add a regression test for a bug fix. Check both sides of API changes.
  For UI changes, check mobile and desktop layouts, keyboard use and the production build.
- Review the diff and run `git diff --check`. Report what changed, what you verified and what remains
  untested. Distinguish mocked checks from live service tests. Keep replies direct.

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
- Keep original thoughts, private history, saved advice and existing Future You letters encrypted on the device.
  New letters can no longer be written; never erase or rewrite saved ones.
  Never upload history, bookmarks or letters. Compute personal summaries locally.
- Keep encryption keys in memory. Require sign-in after reload. Never fall back to plaintext,
  overwrite unreadable history or erase local data on session expiry.
- Clear local account data after confirmed account deletion. Shared entries remain in the index
  unless the author deletes them individually first.
- Use fictional inputs for development and tests. Local anonymisation can miss identifying details.

## Architecture and conventions

- Use strict TypeScript, React with Vite and Tailwind. Design for 375px first.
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
  reminders opt-in. Resurface saved advice and existing private letters when the same theme returns.

## Stack and commands

Use Python 3.11 and uv for the backend. Change dependencies in `backend/pyproject.toml` and commit
`backend/uv.lock` with it. Use Node.js 22 and npm for the frontend.

| Task | Directory | Command |
| --- | --- | --- |
| Start local services | repo root | `docker compose up -d` |
| Install backend dependencies | `backend/` | `uv sync` |
| Test and lint | `backend/` | `uv run pytest` and `uv run ruff check .` |
| Preview demo data | `backend/` | `uv run python -m scripts.seed_elastic --dry-run` |
| Run the API locally | `backend/` | `uv run uvicorn main:app --reload --no-access-log` |
| Install frontend dependencies | `frontend/` | `npm ci` |
| Check the frontend | `frontend/` | `npm run typecheck`, `npm run lint`, `npm run build` |
| Browser tests | `frontend/` | `npx playwright test` |

Follow the README for service configuration. Free port 3000 before running Playwright.

## Git

- Branch from the latest `main`. Use `<type>/<short-description>`, such as `build/uv-migration`
  or `fix/search-timeout`. Use one draft PR per feature. Never push directly to `main`.
- Stage one logical change at a time. Aim for 100–200 lines of source per commit. Keep generated
  lockfiles intact and put oversized file deletions in separate commits.
- Use the configured Git author and short messages such as `fix: preserve drafts on search failure`.
  Do not add co-author trailers.
- Commit, push, merge or deploy only when the user requests that action. Leave PRs unmerged for review
  unless explicitly asked to merge. Check CI before merging.
