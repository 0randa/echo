# Echo maintainer handoff

**14 December 2026** · [0randa/echo](https://github.com/0randa/echo) · `build/vite-migration` · base `af22813`

## Start here

[Backend verification](https://github.com/0randa/echo/pull/1) and the [uv migration](https://github.com/0randa/echo/pull/3) are merged. The [Vite branch](https://github.com/0randa/echo/pulls?q=is%3Apr+head%3Abuild%2Fvite-migration) replaces Next.js with a React single-page app. It preserves the current features, FastAPI contracts and encrypted storage format.

**Before merging**, check the latest PR checks and review the dependency findings below. Keep this PR focused on Vite. Leave merging and deployment to the maintainer unless expressly requested.

## Run and review

Follow the [README](../README.md) for setup and [AGENTS.md](../AGENTS.md) for development conventions. Use fictional data. For local checks, keep NanoGPT pointed at the loopback mock. It always returns a work-stress example.

| Area | Where to look |
| --- | --- |
| Browser entry and navigation | [main.tsx](../frontend/src/main.tsx) mounts the theme, error boundary and [App.tsx](../frontend/src/App.tsx). Screens still use React state. |
| API routing | [Vite](../frontend/vite.config.ts) proxies local requests. [Caddy](../frontend/Caddyfile) serves the Docker build and proxies production requests. |
| Local data | [Storage](../frontend/src/lib/storage.ts) and [encryption](../frontend/src/lib/crypto.ts) keep private records on this device. |
| Backend | [Architecture](ARCHITECTURE.md) covers Qwen, classification, MiniLM, Elasticsearch and PostgreSQL ownership. [Privacy](PRIVACY.md) covers deletion and failure modes. |

From `frontend/` with Node 22.12 or later in the 22.x series, run the checks in order. Free port 3000 first.

```sh
npm ci
npm run typecheck
npm run lint
npm run build
npx playwright test
TEST_BUILD=1 npx playwright test
```

### Hosting and existing users

- Serve `dist/` over HTTPS on the same scheme, hostname and port as before. Changing origin makes existing browser storage inaccessible. Keep the original site available until users can sign in and verify their history.
- The public API path defaults to `/api/v1`. Static hosts must proxy it or supply `VITE_API_URL` at build time. Replace any old `NEXT_PUBLIC_API_URL` setting. Keep secrets out of browser variables.
- The production frontend image listens on port 3000 and forwards API requests to `http://backend:8000` by default. Set `BACKEND_URL` to override the upstream. Terminate TLS at the host and keep request bodies and IPs out of logs.
- If the rollout fails, restore the previous frontend on the same origin. No database migration or local data reset is required.

## Verification evidence

| Check | Result |
| --- | --- |
| Vite | Clean offline npm install, strict TypeScript, ESLint, production build and Compose configuration passed. |
| Chromium | All 22 tests passed separately on the dev server, production preview and Docker image. Tests cover mobile and desktop, local fonts, dark mode, failed drafts, safety resources, advice and encrypted history. API responses were mocked. |
| Upgrade | Saved a fictional thought in the prior Next.js build, switched to Vite on the same origin and signed in again. History opened and the encrypted record stayed byte-for-byte identical. |
| Production image | Built with Node 22 and served with Caddy. The health check passed. An independent request through the proxy returned the expected weekly count from a disposable API stub. |
| Earlier backend checks | 42 pytest tests and Ruff passed after the uv migration. The backend image started with its source mounted, and MiniLM produced a normalised 384-dimensional vector. |

The earlier full-stack run used the previous frontend, FastAPI, PostgreSQL, Elasticsearch, Ollama and MiniLM with a mock classifier. It seeded 48 thoughts and 24 advice entries. It verified ranked matches, pagination, ownership, deletion and safe failure during Ollama and Elasticsearch outages. The Vite checks did not repeat that live stack or exercise a hosted deployment.

## Open work

1. **Review dependency advisories.** The Vite build reported 16 development dependency findings, including one critical finding in `cross-spawn` via ESLint. The final image copies only static output and the Caddy configuration. Build tooling still needs review. Run `npm audit` in `frontend/`, review compatible fixes and repeat the build and browser tests.
2. **Confirm credential revocation.** The local environment no longer uses the historical NanoGPT, Elastic or JWT credentials. Identify the provider account owners and confirm revocation. Replace reused JWT signing secrets elsewhere. Never paste old values into reports.
3. **Keep the core demo small.** Preserve the breathing logo, animated count, similarity ranking, safety resources, peer advice and encrypted history. Elasticsearch powers similarity, pagination and weekly counts. The original pitch targeted Best Use of Elastic Technology.
4. **Next proposed feature PR** is retiring Future You letters. Confirm the intended treatment of existing encrypted letters before removing access. Keep reminder removal, onboarding changes and navigation simplification in separate reviews. These features are still present.
