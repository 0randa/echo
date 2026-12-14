# How Echo finds a match

[The home page](../frontend/src/App.tsx) coordinates the breathing logo, editor, processing pause and count reveal. Weekly theme counts drive the animation. When the app uses demo aggregates it labels them. A failed submission keeps the draft available for retry.

## From a thought to a card

1. The browser posts the thought through [the API client](../frontend/src/lib/api.ts). The [thought router](../backend/routers/thoughts.py) uses [shared submission checks](../backend/routers/submissions.py) to run local Qwen via Ollama. Invalid model output stops processing. A pattern pass then masks emails, URLs and phone numbers the model missed.
2. [NanoGPT](../backend/services/ai.py) rewrites the anonymised thought and assigns a theme. [MiniLM](../backend/services/embeddings.py) embeds the result locally.
3. [Elasticsearch](../backend/services/elastic.py) ranks entries with vectors in that theme by cosine similarity, excludes the submitted message and paginates with `search_after`. The count measures entries. One author can contribute several.
4. [PostgreSQL](../backend/database.py) links accounts to message IDs and themes. Echo checks ownership before deleting an entry or attaching advice.
5. The browser shows support resources above cards for higher-risk themes. Those resources render locally. Opening a highlighted card loads the author’s advice in a bottom sheet.

## When someone comes back

In **Past thoughts**, authors can share what helped. The [advice router](../backend/routers/resolution.py) runs local anonymisation and preserves the resulting wording. It skips NanoGPT.

[Storage](../frontend/src/lib/storage.ts) and [encryption](../frontend/src/lib/crypto.ts) keep original thoughts, saved advice and private letters on the device. New letters can no longer be written; earlier ones stay readable. When a theme returns, the browser can show related bookmarks and letters. See [privacy and limitations](PRIVACY.md) for deletion behaviour and failure modes.
