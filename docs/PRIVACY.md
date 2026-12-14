# Privacy and limitations

Echo is a peer-support prototype. Use fictional examples for demos and testing. Local anonymisation can miss names and other identifying details even when the model returns valid output.

## Where information goes

| Location | Data and access |
| --- | --- |
| Browser | Encrypted original thoughts, bookmarks and Future You letters saved earlier (new letters can no longer be written). The key stays in memory. Sign in again after a reload. Session expiry leaves encrypted records intact. Clearing site data removes them. |
| Echo and local Ollama | Raw submissions arrive in request bodies and are processed in memory. Failed or malformed anonymisation stops the request. After the model, fixed patterns mask emails, URLs and phone numbers it missed. |
| NanoGPT | Receives anonymised thoughts for rewriting and classification. Advice skips this step. |
| Elasticsearch | Shared text, vectors and advice without account identifiers. Thoughts store only the ISO week. Advice stores the submission date. |
| PostgreSQL | Email, bcrypt password hash and ownership links. Each link holds the account ID, message ID, theme and exact `created_at` time. Access to both databases could connect an account to a shared entry, and the links alone give a per-account timeline of themes. |

**Delete shared entries individually before deleting an account** if you want them removed. Account deletion clears ownership links and local data on this device. Shared entries remain searchable. Older entries without ownership links cannot be managed through the account routes. Anonymous submissions create no ownership link, so they cannot be deleted or given advice later.

Advice appears verbatim after anonymisation with no content moderation. Only the thought's author can attach it.

## Before a wider rollout

- Require HTTPS. Keep databases and Ollama private. Disable IP and request-body logging in proxies, monitoring and application services. Keep submitted values out of validation errors and traces.
- Treat historical NanoGPT, Elastic and JWT credentials as compromised. The provider account owners must confirm revocation of both API keys. Replace any reused JWT secret and sign in again. Check older installations for a seeded demo account. Repository cleanup leaves Git history and existing databases intact.
- Test missed identifiers and latency with fictional inputs against real services. Exact scoring grows more expensive as a theme grows. Rate limiting operates per process. It keys on unsalted SHA-256 hashes of the IP or account ID, held in memory and never logged. An unsalted IPv4 hash can be reversed by brute force from a memory dump. The backend trusts the first `X-Forwarded-For` entry, so it must only be reachable through the proxy.
- Test search and indexing failures separately. Submission failures return 503 and preserve the draft. PostgreSQL and Elasticsearch do not share a transaction, so an ambiguous write timeout or failed cleanup can still leave an orphaned entry.
