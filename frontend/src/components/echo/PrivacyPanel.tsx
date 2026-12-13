"use client";

import { ChevronLeft, Smartphone, Server, Wand2, Database, ArrowDown } from "lucide-react";

interface PrivacyPanelProps {
  onBack: () => void;
}

const PIPELINE_STAGES = [
  {
    icon: Smartphone,
    label: "Your device",
    color: "bg-echo-privacy-green-bg",
    iconColor: "text-echo-privacy-green",
    enters: "Your exact words",
    exits: "Sent securely to our server",
    note: "Your raw thought is typed on your device and sent over an encrypted connection. It is never saved on your device or anywhere else — it exists only long enough to be anonymised.",
  },
  {
    icon: Server,
    label: "Our server",
    color: "bg-echo-privacy-blue-bg",
    iconColor: "text-echo-privacy-blue",
    enters: "Your words (in transit only)",
    exits: "Sent straight to the anonymiser",
    note: "Your thought travels to our server over an encrypted connection. It is never written to disk, never logged, and handled only in memory.",
  },
  {
    icon: Wand2,
    label: "Anonymiser",
    color: "bg-echo-privacy-pink-bg",
    iconColor: "text-echo-privacy-pink",
    enters: "Your original words",
    exits: "Scrubbed emotion — no details",
    note: "A small AI running on our server strips out any identifying details — names, places, relationships — while keeping the emotional core. Your original words are then discarded immediately and permanently.",
  },
  {
    icon: Wand2,
    label: "Claude AI",
    color: "bg-echo-privacy-purple-bg",
    iconColor: "text-echo-privacy-purple",
    enters: "Anonymised emotion only",
    exits: "Natural, humanised phrasing",
    note: "Claude never sees your original words. It only receives the scrubbed emotional core, which it rewrites into a natural-sounding sentence so it can be matched with others who felt the same way.",
  },
  {
    icon: Database,
    label: "Search index",
    color: "bg-echo-privacy-orange-bg",
    iconColor: "text-echo-privacy-orange",
    enters: "Humanised, anonymous thought",
    exits: "Similar thoughts from others",
    note: "The search index holds no names, no accounts, no device info — only anonymised emotional patterns. Nothing stored here can be traced back to you or anyone else.",
  },
] as const;

export function PrivacyPanel({ onBack }: PrivacyPanelProps) {
  return (
    <div className="echo-scroll-area flex flex-1 flex-col overflow-y-auto overflow-x-hidden">
      {/* Header */}
      <div
        className="sticky top-0 z-50 flex items-center gap-3 px-5 pb-4 pt-4 backdrop-blur-2xl"
        style={{ background: "var(--echo-header-blur)" }}
      >
        <button
          onClick={onBack}
          className="flex h-[38px] w-[38px] items-center justify-center rounded-full text-echo-text transition-colors active:bg-black/5"
          aria-label="Go back"
        >
          <ChevronLeft size={22} />
        </button>
        <h2 className="font-serif text-xl font-normal tracking-tight text-echo-text">
          Your privacy
        </h2>
      </div>

      <div className="mx-auto w-full max-w-xl px-4 pb-12">
        {/* Intro */}
        <div className="mb-5 rounded-2xl bg-echo-card p-5 shadow-[0_1px_12px_rgba(44,40,37,0.05)]">
          <h3 className="mb-2 text-sm font-medium text-echo-text">
            Your words are never stored
          </h3>
          <p className="text-[13.5px] font-light leading-relaxed text-echo-text-soft">
            Echo was designed from the ground up so that your raw words are
            never saved anywhere. They are anonymised in real time and
            immediately discarded. The pipeline below shows exactly what
            happens at each step — no hidden steps, no surprises.
          </p>
        </div>

        {/* Pipeline */}
        <h3 className="mb-3 px-1 text-xs font-medium uppercase tracking-widest text-echo-text-soft">
          What happens to your thought
        </h3>

        <div className="mb-5 space-y-0">
          {PIPELINE_STAGES.map((stage, idx) => {
            const Icon = stage.icon;
            return (
              <div key={stage.label}>
                <div className="rounded-2xl bg-echo-card p-4 shadow-[0_1px_12px_rgba(44,40,37,0.05)]">
                  <div className="mb-3 flex items-center gap-3">
                    <div
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${stage.color}`}
                    >
                      <Icon size={17} className={stage.iconColor} />
                    </div>
                    <span className="text-sm font-medium text-echo-text">
                      {stage.label}
                    </span>
                  </div>
                  <div className="mb-2 grid grid-cols-2 gap-2">
                    <div className="rounded-xl bg-echo-highlight px-3 py-2">
                      <p className="mb-0.5 text-[10px] font-medium uppercase tracking-wider text-echo-text-soft">
                        Receives
                      </p>
                      <p className="text-[12px] font-light text-echo-text">
                        {stage.enters}
                      </p>
                    </div>
                    <div className="rounded-xl bg-echo-highlight px-3 py-2">
                      <p className="mb-0.5 text-[10px] font-medium uppercase tracking-wider text-echo-text-soft">
                        Passes on
                      </p>
                      <p className="text-[12px] font-light text-echo-text">
                        {stage.exits}
                      </p>
                    </div>
                  </div>
                  <p className="text-[12px] font-light leading-relaxed text-echo-text-soft">
                    {stage.note}
                  </p>
                </div>
                {idx < PIPELINE_STAGES.length - 1 && (
                  <div className="flex justify-center py-1.5">
                    <ArrowDown size={16} className="text-echo-text-soft/40" />
                  </div>
                )}
              </div>
            );
          })}
        </div>

      </div>
    </div>
  );
}
