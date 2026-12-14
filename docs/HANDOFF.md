# Echo maintainer handoff

**14 December 2026** · [0randa/echo](https://github.com/0randa/echo) · `main`

## What to preserve

Echo is a small UNIHACK 2026 peer-support demo. The main interaction is tapping the breathing logo, sharing a thought, seeing a count of similar entries and opening a card to read what helped. Keep the pause and animated reveal. Preserve drafts on failure and show local safety resources above higher-risk results.

The count represents entries, including repeat authors. The app labels demo aggregates. Synthetic seed entries also contribute to search and counts. Use a dedicated development index.

## Where to work

| Task | Start here |
| --- | --- |
| Run the stack or tests | [README](../README.md) and [Compose](../compose.yaml) |
| Change the interaction | [Home page](../frontend/src/app/page.tsx) and [Echo components](../frontend/src/components/echo/) |
| Trace submission, matching and advice | [Architecture](ARCHITECTURE.md) and [shared submission checks](../backend/routers/submissions.py) |
| Review local data and deletion | [Privacy](PRIVACY.md) and [browser storage](../frontend/src/lib/storage.ts) |
| Preview demo data | [Seed module](../backend/scripts/seed_elastic.py) |
| Check project rules | [AGENTS.md](../AGENTS.md). CLAUDE.md imports the same file. |

## Repository changes

- One root Compose file and environment example replace the duplicate setup. The project name stays `infra` to reuse existing resources. PostgreSQL, Ollama and Elasticsearch publish only to the local host.
- Demo seeding moved to `backend/scripts/`. Previewing the data no longer loads MiniLM. The old fixed-account helper and standalone verification scripts were retired. Maintained backend tests live under `backend/tests/`.
- Unused UI primitives, unused frontend dependencies, stock assets, old mockups and generated reports were removed. Echo now ships as a responsive web app. The native build workflow and dependencies have been removed.
- The README, architecture and privacy guides replace the historical pitch, specifications and planning notes. The previous versions remain available in Git.

## Verification at handoff

| Check | Result |
| --- | --- |
| Docker Compose | Configuration validated for all five services. Stack startup untested. |
| Backend | 39 tests passed and Ruff passed. The cleanup replaced the older 416-test suite with focused tests. Coverage is not directly comparable. |
| Frontend | Clean npm install, typecheck, lint and production build passed. |
| Browser | 20 existing mobile and desktop Chromium tests passed using mocked API responses. |
| Demo seed | The offline preview matches the bulk actions for 48 thoughts and 24 advice entries across eight themes. Embeddings were stubbed for the comparison. |
| Pending | Live Ollama, NanoGPT, Elasticsearch and PostgreSQL remain unverified. |

## Next steps

1. Follow the [local setup](../README.md#run-locally). Preview the seed plan with `docker compose exec backend python -m scripts.seed_elastic --dry-run`. Avoid `--force`, which deletes indices.
2. Use a fictional account and disposable data. Verify that a thought returns ranked cards, an author can attach advice and a second account cannot edit or delete that entry. Confirm that a reload requires sign-in and encrypted history survives it.
3. In an isolated environment, test an unavailable anonymiser. The submission should stop, the draft should remain and no raw text should reach external services or logs. Review the [deployment risks](PRIVACY.md#before-a-wider-rollout) before hosting.
4. Review changes one logical group at a time. Pair moves with their new paths and include README images with the README. Aim for 100–200 changed lines per commit. Keep each oversized deletion intact in its own commit. Use the configured Git author without co-author trailers.
