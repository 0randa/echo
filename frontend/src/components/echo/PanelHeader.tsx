import { ChevronLeft } from "lucide-react";

/** Renders the sticky title and back button for a full-screen panel. */
export function PanelHeader({
  title,
  onBack,
  backButtonActiveClass = "active:bg-black/5",
}: {
  title: string;
  onBack: () => void;
  backButtonActiveClass?: string;
}) {
  return (
    <div
      className="sticky top-0 z-50 flex items-center gap-3 px-5 pb-4 pt-4 backdrop-blur-2xl"
      style={{ background: "var(--echo-header-blur)" }}
    >
      <button
        onClick={onBack}
        className={`flex h-[38px] w-[38px] items-center justify-center rounded-full text-echo-text transition-colors ${backButtonActiveClass}`}
        aria-label="Go back"
      >
        <ChevronLeft size={22} />
      </button>
      <h2 className="font-serif text-xl font-normal tracking-tight text-echo-text">{title}</h2>
    </div>
  );
}
