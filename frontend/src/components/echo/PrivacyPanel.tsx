"use client";

import { ChevronLeft } from "lucide-react";

const privacy = [
  [
    "On your device",
    "Echo encrypts your original thoughts, saved advice and letters in this browser. Sign in again after a reload to unlock them. Anyone using an unlocked session can read them. Clearing browser data removes these copies.",
  ],
  [
    "When you share",
    "Your words travel to Echo’s server. A local model looks for identifying details and replaces them before further processing. It can miss details, so leave out names, addresses and anything that could identify you or someone else.",
  ],
  [
    "What others see",
    "NanoGPT rewrites the processed thought and assigns a theme. Echo searches those shared versions for similar experiences. Advice goes through the local model only and is shown without rewriting. Letters to yourself stay on this device.",
  ],
  [
    "What connects to your account",
    "Echo stores your email, a password hash and the IDs and themes of your submissions. The search index contains message IDs without account details. Someone with access to both stores could link a shared entry to an account.",
  ],
  [
    "Removing data",
    "Delete individual thoughts from Past thoughts to remove their shared versions and attached advice. Deleting your account clears account links and this browser’s Echo data. Shared entries remain in the search index.",
  ],
];

export function PrivacyPanel({ onBack }: { onBack: () => void }) {
  return (
    <div className="echo-scroll-area flex-1 overflow-y-auto text-echo-text">
      <header className="sticky top-0 flex items-center gap-3 bg-echo-bg px-5 py-4">
        <button
          className="flex h-11 w-11 items-center justify-center rounded-full"
          aria-label="Go back"
          onClick={onBack}
        >
          <ChevronLeft size={22} />
        </button>
        <h2 className="font-serif text-xl">Privacy</h2>
      </header>
      <div className="mx-auto max-w-xl space-y-6 px-6 pb-12">
        {privacy.map(([heading, text]) => (
          <section key={heading}>
            <h3 className="mb-2 font-serif text-lg">{heading}</h3>
            <p className="text-sm leading-relaxed text-echo-text-soft">{text}</p>
          </section>
        ))}
      </div>
    </div>
  );
}
