# Echo review

This review assumes a small portfolio demo with a seeded index and one API process. It covers submission, retrieval, advice, local storage, account controls, build configuration and the tests covering those paths.

## Highest priority

1. **Exposed configuration.** The tracked environment example contained apparent API keys. The example now uses empty values and local endpoints. Removing values from the working tree leaves previous commits intact. Rotate both keys if they were valid. Existing installations should also check for the old automatically seeded demo account.
2. **Raw text could leave the server.** An admin switch selected a cloud anonymiser. Malformed local model responses also returned the original input. The switch and dashboard are gone. Both submissions now require valid local model output. Validation errors expose only error types. A valid empty replacement list still relies on model judgement.
3. **Ownership was missing.** Cards expose message IDs. Knowing an ID was enough to attach advice, and any authenticated user could delete a thought. Both actions now check the account link and lock it during the operation. Legacy entries without a link cannot be managed through these routes.
4. **History could disappear.** After a refresh, the JWT survived while the encryption key was lost. The next write could replace encrypted history with plaintext. Echo now asks for sign-in after a reload and refuses to overwrite unreadable data. Session expiry no longer clears local records.

## Product and implementation

5. **Invented activity obscured failures.** The app could generate matches, incoming cards and a personal letter during an outage. Submitted results now come from the API. Demo weekly aggregates are labelled. The breathing pause, animated reveal, safety resources, bookmarks, personal letters and peer advice remain.
6. **Pagination changed the search pool.** The original nearest-neighbour query used the page size as its candidate limit. Echo now scores all entries with a vector in the same theme, excluding the current submission. This stabilises the count across page sizes. Exact scoring costs more as a theme grows.
7. **Multiple interfaces duplicated the same work.** One responsive layout and one panel transition replace parallel render trees. History uses the original match count without per-theme requests. The graph, theme browser, trend dashboards, automated reflection banners, live stream, voice transcription, avatars and admin controls were retired. The original count and monthly aggregate APIs remain for compatibility.

## Before wider use

- Test with a real local model, NanoGPT and Elasticsearch using fictional inputs. Measure missed identifiers and response latency. The default checks isolate external services.
- Load-test the largest theme before expanding the index. Rate limits are process-local. Search and indexing still degrade independently, so an Elasticsearch outage can look like an empty result or leave a submission unavailable to others.
- Validate the Android build and deployment separately. The browser suite uses Chromium with mobile and desktop settings. No hosted environment, stored documents or Git history were migrated.
