/**
 * localStorage helpers for Echo.
 *
 * PRIVACY INVARIANT: Raw thought text ONLY ever lives in this file.
 * No other module should read, write, or transmit raw thought text
 * except through these helpers — and only to/from localStorage.
 *
 * Raw thoughts and future letters are stored encrypted (AES-GCM via crypto.ts).
 * Encrypted blobs are tagged with { v: 1, d: "<iv>:<ciphertext>" }.
 * On first authenticated read of legacy plaintext data, we re-encrypt in place.
 */

import type { LocalThought, FutureLetter, PresenceLevel, SavedAnchor } from "./types";
import {
  JWT_KEY,
  RESOLUTION_PROMPT_WEEKS,
  PRESENCE_THRESHOLDS,
  PROMPT_COOLDOWN_DAYS,
} from "./constants";
import { encrypt, decrypt } from "./crypto";

const THOUGHTS_KEY = "echo_thoughts";
const ONBOARDING_KEY = "echo_onboarding_done";
const FUTURE_LETTERS_KEY = "echo_future_letters";
const SAVED_ANCHORS_KEY = "echo_saved_anchors";
const NOTIFICATION_OPT_IN_KEY = "echo_notification_opt_in";
const LAST_PROMPT_DATE_KEY = "echo_last_prompt_date";
const ADMIN_STATUS_KEY = "echo_is_admin";
const PERSONA_KEY = "echo_persona";

/** Shape stored for encrypted blobs */
interface EncryptedBlob {
  v: 1;
  d: string; // <iv>:<ciphertext> produced by encrypt()
}

function isEncryptedBlob(value: unknown): value is EncryptedBlob {
  return (
    typeof value === "object" &&
    value !== null &&
    (value as Record<string, unknown>)["v"] === 1 &&
    typeof (value as Record<string, unknown>)["d"] === "string"
  );
}

/* ── Thoughts ── */

async function writeList<T>(key: string, values: T[]): Promise<void> {
  const blob: EncryptedBlob = { v: 1, d: await encrypt(JSON.stringify(values)) };
  localStorage.setItem(key, JSON.stringify(blob));
}

async function readList<T>(key: string): Promise<T[]> {
  const raw = localStorage.getItem(key);
  if (!raw) return [];
  const stored: unknown = JSON.parse(raw);
  // Never replace unreadable data with an empty history.
  const values = isEncryptedBlob(stored) ? JSON.parse(await decrypt(stored.d)) : stored;
  if (!Array.isArray(values)) throw new Error("Invalid local history");
  if (!isEncryptedBlob(stored)) await writeList(key, values);
  return values;
}

const readThoughts = () => readList<LocalThought>(THOUGHTS_KEY);
const readFutureLetters = () => readList<FutureLetter>(FUTURE_LETTERS_KEY);
const readSavedAnchors = () => readList<SavedAnchor>(SAVED_ANCHORS_KEY);

export async function saveThought(
  messageId: string,
  rawText: string,
  themeCategory: string,
  matchCount?: number,
  anonymisedText?: string
): Promise<void> {
  const thoughts = await readThoughts();
  thoughts.unshift({
    message_id: messageId,
    raw_text: rawText,
    anonymised_text: anonymisedText,
    theme_category: themeCategory,
    timestamp: Date.now(),
    is_resolved: false,
    match_count: matchCount,
  });
  await writeList(THOUGHTS_KEY, thoughts);
}

export async function getThoughtHistory(): Promise<LocalThought[]> {
  return readThoughts();
}

export async function resolveThought(messageId: string, resolutionText: string): Promise<void> {
  const thoughts = await readThoughts();
  const index = thoughts.findIndex((t) => t.message_id === messageId);
  if (index === -1) return;
  thoughts[index].is_resolved = true;
  thoughts[index].resolution_timestamp = thoughts[index].resolution_timestamp ?? Date.now();
  thoughts[index].resolution_text = resolutionText;
  await writeList(THOUGHTS_KEY, thoughts);
}

export async function deleteThought(messageId: string): Promise<void> {
  const thoughts = (await readThoughts()).filter((t) => t.message_id !== messageId);
  await writeList(THOUGHTS_KEY, thoughts);
}

export async function getUnresolvedOlderThan(weeks: number): Promise<LocalThought[]> {
  const cutoff = Date.now() - weeks * 7 * 24 * 60 * 60 * 1000;
  return (await readThoughts()).filter((t) => !t.is_resolved && t.timestamp < cutoff);
}

export async function getPromptCandidates(): Promise<LocalThought[]> {
  return getUnresolvedOlderThan(RESOLUTION_PROMPT_WEEKS);
}

/* ── Notification opt-in (sync — stores a simple boolean flag) ── */

export function getNotificationOptIn(): boolean {
  if (typeof window === "undefined") return false;
  return localStorage.getItem(NOTIFICATION_OPT_IN_KEY) === "true";
}

export function setNotificationOptIn(enabled: boolean): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(NOTIFICATION_OPT_IN_KEY, enabled ? "true" : "false");
}

/* ── Delayed prompt helpers ── */

/**
 * Record the timestamp of the most-recent delayed prompt display so
 * we can enforce the PROMPT_COOLDOWN_DAYS cooldown.
 */
export function setLastPromptDate(timestamp: number): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(LAST_PROMPT_DATE_KEY, String(timestamp));
}

function getLastPromptDate(): number {
  if (typeof window === "undefined") return 0;
  const raw = localStorage.getItem(LAST_PROMPT_DATE_KEY);
  return raw ? Number(raw) : 0;
}

export async function getNextPromptCandidate(): Promise<LocalThought | null> {
  const lastPrompt = getLastPromptDate();
  const cooldownMs = PROMPT_COOLDOWN_DAYS * 24 * 60 * 60 * 1000;

  if (lastPrompt > 0 && Date.now() - lastPrompt < cooldownMs) {
    return null;
  }

  const candidates = await getPromptCandidates();
  return candidates.length > 0 ? candidates[0] : null;
}

/* ── JWT / Onboarding (no sensitive text — remain sync) ── */

export function saveJwt(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(JWT_KEY, token);
}

export function getJwt(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(JWT_KEY);
}

export function clearJwt(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(JWT_KEY);
}

export function clearAllData(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(THOUGHTS_KEY);
  localStorage.removeItem(JWT_KEY);
  localStorage.removeItem(ONBOARDING_KEY);
  localStorage.removeItem(FUTURE_LETTERS_KEY);
  localStorage.removeItem(SAVED_ANCHORS_KEY);
  localStorage.removeItem(NOTIFICATION_OPT_IN_KEY);
  localStorage.removeItem(LAST_PROMPT_DATE_KEY);
  localStorage.removeItem(ADMIN_STATUS_KEY);
  localStorage.removeItem(PERSONA_KEY);
}

export function hasCompletedOnboarding(): boolean {
  if (typeof window === "undefined") return false;
  return localStorage.getItem(ONBOARDING_KEY) === "true";
}

export function markOnboardingComplete(): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ONBOARDING_KEY, "true");
}

/* ── Future You letters ── */

export async function saveFutureLetter(
  messageId: string,
  themeCategory: string,
  letterText: string
): Promise<void> {
  const letters = await readFutureLetters();
  letters.unshift({
    message_id: messageId,
    theme_category: themeCategory,
    letter_text: letterText,
    timestamp: Date.now(),
  });
  await writeList(FUTURE_LETTERS_KEY, letters);
}

export async function getFutureLettersForTheme(themeCategory: string): Promise<FutureLetter[]> {
  return (await readFutureLetters()).filter((letter) => letter.theme_category === themeCategory);
}

/* ── Saved anchors ── */

export async function saveAnchor(anchor: Omit<SavedAnchor, "saved_at">): Promise<void> {
  const anchors = await readSavedAnchors();
  const deduped = anchors.filter((saved) => saved.message_id !== anchor.message_id);
  deduped.unshift({
    ...anchor,
    saved_at: Date.now(),
  });
  await writeList(SAVED_ANCHORS_KEY, deduped);
}

export async function getSavedAnchorsForTheme(themeCategory: string): Promise<SavedAnchor[]> {
  return (await readSavedAnchors()).filter((anchor) => anchor.theme_category === themeCategory);
}

/* ── Presence level (pure computation — remains sync) ── */

export function presenceLevelFromCount(count: number): PresenceLevel {
  let level: PresenceLevel = 0;
  for (const threshold of PRESENCE_THRESHOLDS) {
    if (count >= threshold.min) {
      level = threshold.level;
    }
  }
  return level;
}
