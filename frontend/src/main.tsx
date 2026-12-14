import { createRoot } from "react-dom/client";
import EchoApp from "./App";
import { DarkModeToggle } from "@/components/echo/DarkModeToggle";
import { ErrorBoundary } from "@/components/echo/ErrorBoundary";
import { ThemeProvider } from "@/lib/theme";
import "./index.css";

// Keep the existing gesture behaviour on mobile and trackpads.
for (const gesture of ["gesturestart", "gesturechange", "gestureend"]) {
  document.addEventListener(gesture, (event) => event.preventDefault(), { passive: false });
}
document.addEventListener("touchstart", (event) => {
  if (event.touches.length > 1) event.preventDefault();
}, { passive: false });
document.addEventListener("wheel", (event) => {
  if (event.ctrlKey) event.preventDefault();
}, { passive: false });

createRoot(document.getElementById("root")!).render(
  <ThemeProvider>
    <ErrorBoundary>
      <EchoApp />
    </ErrorBoundary>
    <DarkModeToggle />
  </ThemeProvider>
);
