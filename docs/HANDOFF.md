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

The isolated stack ran PostgreSQL 15, Elasticsearch 8.13, Qwen 3.5 0.8B via Ollama, MiniLM and FastAPI in Docker. Next.js ran locally with Chromium at 375px. The API used a temporary HTTPS certificate. NanoGPT alone was replaced with a deterministic loopback mock.

- Seeded 48 fictional thoughts and 24 advice entries. One synthetic name was removed by Qwen. This single example cannot establish anonymisation accuracy.
- Verified registration, login, six initial ranked matches, exclusion of the submitted entry, pagination, verbatim advice and cross-account restrictions.
- Verified deleting a thought removed its advice. Deleting an account left the shared entry available and removed ownership. Browser reload required sign-in and restored encrypted history.
- Stopping Ollama returned 503, preserved the draft and made zero classifier requests. A stopped Elasticsearch cluster originally returned false success. After the fix, both a stopped cluster and a write-blocked index returned 503. The browser retained its draft and the healthy API flow passed again after recovery.
- The backend suite passed 42 tests. See [PR checks](https://github.com/0randa/echo/pull/1/checks) for hosted build and browser results.

## Outstanding risks

- A redacted history scan found two historical API keys and a JWT secret. The local configuration no longer uses those credentials. Identify the NanoGPT and Elastic account owners and confirm revocation. Replace reused signing secrets on any other installations.
- Live NanoGPT classification, hosted deployment and production load remain untested. The local mock always selects work stress, so it cannot validate theme accuracy.
- See [privacy and limitations](PRIVACY.md) before using the app beyond fictional demos.
