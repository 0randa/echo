"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { Capacitor } from "@capacitor/core";

import { motion, AnimatePresence } from "framer-motion";
import { Target } from "lucide-react";

import type {
  AppScreen,
  ThoughtResponse,
  FutureLetter,
  LocalThought,
  SavedAnchor,
} from "@/lib/types";
import {
  PROCESSING_MIN_DURATION_MS,
} from "@/lib/constants";
import {
  saveThought,
  getThoughtHistory,
  deleteThought,
  resolveThought as resolveThoughtLocal,
  saveJwt,
  clearJwt,
  clearAllData,
  hasCompletedOnboarding,
  markOnboardingComplete,
  saveFutureLetter,
  getFutureLettersForTheme,
  saveAnchor,
  getSavedAnchorsForTheme,
  presenceLevelFromCount,
  getNotificationOptIn,
  setNotificationOptIn,
  getNextPromptCandidate,
  setLastPromptDate,
} from "@/lib/storage";
import { initializeKey, clearKey } from "@/lib/crypto";
import {
  submitThought,
  getSimilarThoughts,
  submitResolution,
  getResolution,
  login,
  register,
  deleteAccount,
  deleteThoughtFromServer,
  getThemeAggregates,
  ApiError,
} from "@/lib/api";
import { THEME_DISPLAY_LABELS } from "@/lib/constants";
import { useDeviceType } from "@/lib/hooks";

import { EchoLogo } from "@/components/echo/EchoLogo";
import { ThoughtInput } from "@/components/echo/ThoughtInput";
import { ProcessingScreen } from "@/components/echo/ProcessingScreen";
import { CountReveal } from "@/components/echo/CountReveal";
import { ThoughtCardList } from "@/components/echo/ThoughtCard";
import { BottomSheet } from "@/components/echo/BottomSheet";
import { HistoryPanel } from "@/components/echo/HistoryPanel";
import { AccountPanel } from "@/components/echo/AccountPanel";
import { AboutPanel } from "@/components/echo/AboutPanel";
import { PrivacyPanel } from "@/components/echo/PrivacyPanel";
import { MenuOverlay } from "@/components/echo/MenuOverlay";
import { HamburgerButton } from "@/components/echo/HamburgerButton";
import { OnboardingScreen } from "@/components/echo/OnboardingScreen";
import { AuthScreen } from "@/components/echo/AuthScreen";
import { SafetyBanner } from "@/components/echo/SafetyBanner";
import { FutureYouBanner } from "@/components/echo/FutureYouBanner";
import { SavedAnchorsBanner } from "@/components/echo/SavedAnchorsBanner";
import { DelayedPromptSheet } from "@/components/echo/DelayedPromptSheet";

async function hapticTap() {
  if (Capacitor.isNativePlatform()) {
    const { Haptics, ImpactStyle } = await import("@capacitor/haptics");
    await Haptics.impact({ style: ImpactStyle.Light });
  }
}

export default function EchoApp() {
  const deviceType = useDeviceType();
  const isDesktop = deviceType === "desktop";

  const [screen, setScreen] = useState<AppScreen>("onboarding");
  const [inputOpen, setInputOpen] = useState(false);
  const [thoughtText, setThoughtText] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [bottomSheetThought, setBottomSheetThought] =
    useState<ThoughtResponse | null>(null);
  const [notificationsEnabled, setNotificationsEnabled] = useState(() => getNotificationOptIn());
  const [promptThought, setPromptThought] = useState<LocalThought | null>(null);

  const [matchCount, setMatchCount] = useState(0);
  const [similarThoughts, setSimilarThoughts] = useState<ThoughtResponse[]>([]);
  const [countAnimDone, setCountAnimDone] = useState(false);


  const [currentMessageId, setCurrentMessageId] = useState<string | null>(null);
  const [searchAfterCursor, setSearchAfterCursor] = useState<string[] | undefined>(undefined);
  const [hasMoreThoughts, setHasMoreThoughts] = useState(false);
  const [isLoadingMore, setIsLoadingMore] = useState(false);

  const [submitError, setSubmitError] = useState(false);
  const [notice, setNotice] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [userEmail, setUserEmail] = useState("");

  const [thoughtHistory, setThoughtHistory] = useState<LocalThought[]>([]);
  const [presenceCount, setPresenceCount] = useState(0);
  const [demoPresence, setDemoPresence] = useState(false);
  const [currentThemeCategory, setCurrentThemeCategory] = useState<string | null>(null);
  const [futureLetterMatch, setFutureLetterMatch] = useState<FutureLetter | null>(null);
  const [savedAnchors, setSavedAnchors] = useState<SavedAnchor[]>([]);


  useEffect(() => {
    // A saved token cannot unlock the password-derived, memory-only history key.
    if (hasCompletedOnboarding()) setScreen("auth");
  }, []);

  /* Capacitor native platform setup (Android back button, status bar) */
  const screenRef = useRef(screen);
  screenRef.current = screen;

  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;

    let cleanup: (() => void) | undefined;

    (async () => {
      const { App: CapApp } = await import("@capacitor/app");
      const { StatusBar, Style } = await import("@capacitor/status-bar");

      const isDark = document.documentElement.classList.contains("dark");
      StatusBar.setStyle({ style: isDark ? Style.Dark : Style.Light });
      StatusBar.setBackgroundColor({
        color: getComputedStyle(document.documentElement).getPropertyValue("--echo-bg").trim(),
      });

      const listener = await CapApp.addListener("backButton", () => {
        if (["auth", "onboarding", "processing"].includes(screenRef.current)) return;
        if (screenRef.current !== "home") {
          setScreen("home");
        } else {
          CapApp.minimizeApp();
        }
      });

      cleanup = () => listener.remove();
    })();

    return () => cleanup?.();
  }, []);

  const recentTheme = thoughtHistory[0]?.theme_category;
  useEffect(() => {
    if (screen !== "home") return;
    let active = true;
    getThemeAggregates()
      .then(({ items, isDemo }) => {
        if (!active) return;
        const match = recentTheme ? items.find((a) => a.theme === recentTheme) : items[0];
        setDemoPresence(isDemo);
        setPresenceCount(match?.count ?? 0);
      })
      .catch(() => {
        if (active) setPresenceCount(0);
      });
    return () => {
      active = false;
    };
  }, [screen, recentTheme]);

  /* Check for delayed prompt candidates when the home screen loads */
  useEffect(() => {
    if (screen !== "home") return;
    if (!notificationsEnabled) return;

    getNextPromptCandidate()
      .then((candidate) => {
        if (candidate) {
          setPromptThought(candidate);
          setLastPromptDate(Date.now());
        }
      })
      .catch(() => setNotice("Couldn’t unlock reminders."));
  }, [screen, notificationsEnabled]);

  const refreshHistory = useCallback(() => {
    getThoughtHistory()
      .then(setThoughtHistory)
      .catch(() => setNotice("Couldn’t unlock history. Sign in with the original account."));
  }, []);

  const handleDeleteThought = useCallback(
    async (messageId: string) => {
      try {
        await deleteThoughtFromServer(messageId);
      } catch (err) {
        if (!(err instanceof ApiError && err.status === 404)) {
          setNotice("Couldn’t delete this thought. Please try again.");
          return;
        }
      }
      await deleteThought(messageId);
      refreshHistory();
    },
    [refreshHistory]
  );

  function endSession() {
    clearKey();
    clearJwt();
    setThoughtHistory([]);
    setSavedAnchors([]);
    setFutureLetterMatch(null);
    setPromptThought(null);
    setThoughtText("");
    setNotice("");
    setScreen("auth");
  }

  const handleSubmitThought = useCallback(async () => {
    if (!thoughtText.trim()) return;

    hapticTap();
    setSubmitError(false);
    const rawText = thoughtText;
    setInputOpen(false);
    setScreen("processing");

    const processingStart = Date.now();
    const showResults = async (
      themeCategory: string,
      initialCount: number,
      initialThoughts: ThoughtResponse[],
    ) => {
      setCurrentThemeCategory(themeCategory);
      const deduped = Array.from(
        new Map(initialThoughts.map((t) => [t.message_id, t])).values()
      );
      const [lettersResult, anchorsResult] = await Promise.allSettled([
        getFutureLettersForTheme(themeCategory),
        getSavedAnchorsForTheme(themeCategory),
      ]);
      setFutureLetterMatch(
        lettersResult.status === "fulfilled" && lettersResult.value.length > 0
          ? lettersResult.value[0]
          : null
      );
      setSavedAnchors(
        anchorsResult.status === "fulfilled" ? anchorsResult.value : []
      );

      // Set count + thoughts in the same batch as setScreen("results") so
      // CountReveal always mounts with the correct targetCount (not 0).
      setSimilarThoughts(deduped);
      setMatchCount(initialCount);
      setCountAnimDone(false);
      setScreen("results");
    };

    try {
      const result = await submitThought(rawText);
      await saveThought(result.message_id, rawText, result.theme_category, result.match_count, result.anonymised_text);
      setMatchCount(result.match_count);
      setSimilarThoughts(result.similar_thoughts);
      setCurrentMessageId(result.message_id);
      setSearchAfterCursor(result.search_after);
      setHasMoreThoughts(result.search_after != null);

      const elapsed = Date.now() - processingStart;
      const remainingDelay = Math.max(0, PROCESSING_MIN_DURATION_MS - elapsed);

      setTimeout(() => showResults(result.theme_category, result.match_count, result.similar_thoughts), remainingDelay);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        endSession();
        setAuthError("Your session has expired. Please sign in again.");
        return;
      }
      setSubmitError(true);
      setScreen("home");
      setInputOpen(true);
      return;
    }

    setThoughtText("");
    refreshHistory();
  }, [thoughtText, thoughtHistory, refreshHistory]);

  const loadMoreThoughts = useCallback(async () => {
    if (!currentMessageId || isLoadingMore || !hasMoreThoughts) return;

    setIsLoadingMore(true);
    try {
      const result = await getSimilarThoughts(currentMessageId, searchAfterCursor);
      setSimilarThoughts((prev: ThoughtResponse[]) => {
        const existingIds = new Set(prev.map((t) => t.message_id));
        const fresh = result.thoughts.filter((t) => !existingIds.has(t.message_id));
        return [...prev, ...fresh];
      });
      setSearchAfterCursor(result.search_after);
      setHasMoreThoughts(result.search_after != null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        endSession();
        setAuthError("Your session has expired. Please sign in again.");
      }
      /* Keep existing thoughts on other errors */
    } finally {
      setIsLoadingMore(false);
    }
  }, [currentMessageId, isLoadingMore, hasMoreThoughts, searchAfterCursor]);

  const handleCardTap = useCallback(async (thought: ThoughtResponse) => {
    if (thought.has_resolution && !thought.resolution_text) {
      try {
        const resolution = await getResolution(thought.message_id);
        setBottomSheetThought({ ...thought, resolution_text: resolution?.resolution_text });
      } catch {
        setBottomSheetThought(thought);
      }
    } else {
      setBottomSheetThought(thought);
    }
  }, []);

  const handleSaveAnchor = useCallback(
    async (thought: ThoughtResponse) => {
      if (!thought.resolution_text) return;

      await saveAnchor({
        message_id: thought.message_id,
        theme_category: thought.theme_category,
        humanised_text: thought.humanised_text,
        resolution_text: thought.resolution_text,
      });

      if (thought.theme_category === currentThemeCategory) {
        const anchors = await getSavedAnchorsForTheme(thought.theme_category);
        setSavedAnchors(anchors);
      }
    },
    [currentThemeCategory]
  );

  const handleAuth = useCallback(
    async (email: string, password: string, mode: "login" | "signup") => {
      setAuthLoading(true);
      setAuthError(null);

      try {
        const authFn = mode === "login" ? login : register;
        const result = await authFn({ email, password });
        await initializeKey(password, email);
        saveJwt(result.access_token);
        setUserEmail(email);
        refreshHistory();
        setScreen("home");
      } catch (err) {
        if (err instanceof ApiError) {
          if (err.status === 422) {
            setAuthError("Please check your email and password format.");
          } else if (err.status === 401 || err.status === 400) {
            setAuthError("Invalid email or password.");
          } else if (err.status === 409) {
            setAuthError("An account with this email already exists.");
          } else {
            setAuthError("Something went wrong. Please try again.");
          }
        } else {
          setAuthError("Could not connect to the server. Please try again.");
        }
      } finally {
        setAuthLoading(false);
      }
    },
    [refreshHistory]
  );

  const handleOnboardingComplete = useCallback(() => {
    markOnboardingComplete();
    setScreen("auth");
  }, []);

  const handleResolve = useCallback(
    async (messageId: string, resolutionText: string) => {
      await resolveThoughtLocal(messageId, resolutionText);
      try {
        await submitResolution({
          message_id: messageId,
          resolution_text: resolutionText,
        });
      } catch {
        setNotice("Saved privately. Couldn’t share your advice.");
      }
      refreshHistory();
    },
    [refreshHistory]
  );

  const handleSaveFutureLetter = useCallback(
    async (messageId: string, themeCategory: string, text: string) => {
      await saveFutureLetter(messageId, themeCategory, text);
      refreshHistory();
    },
    [refreshHistory]
  );

  async function handleDeleteAccount() {
    try {
      await deleteAccount();
    } catch {
      setNotice("Couldn’t delete the account. Your local data is still here.");
      return;
    }
    clearAllData();
    endSession();
    setNotificationsEnabled(false);
  }

  const handleNavigate = useCallback((target: AppScreen) => {
    setScreen(target);
  }, []);

  const handleBackToHome = useCallback(() => {
    setScreen("home");
  }, []);

  const handlePromptDismiss = useCallback(() => {
    setPromptThought(null);
  }, []);

  const handlePromptResolve = useCallback(
    (messageId: string, resolutionText: string) => {
      setPromptThought(null);
      handleResolve(messageId, resolutionText);
    },
    [handleResolve]
  );

  const isMainScreen = screen === "home" || screen === "results";
  const PANEL_SCREENS: AppScreen[] = ["thoughts", "account", "about", "privacy"];
  const isPanel = PANEL_SCREENS.includes(screen);
  const showTopBar = isMainScreen;

  const PANEL_TRANSITION = { duration: 0.32, ease: [0.22, 1, 0.36, 1] as const };
  const PANEL_VARIANTS = {
    initial: { x: "100%" },
    animate: { x: 0 },
    exit: { x: "100%" },
  };

  /* ── Shared content renderer ── */
  const renderContent = () => (
    <>
      {/* ── Full-screen non-panel flows ── */}
      {screen === "onboarding" && (
        <OnboardingScreen
          onComplete={handleOnboardingComplete}
          onSkip={handleOnboardingComplete}
        />
      )}

      {screen === "auth" && (
        <AuthScreen
          onAuth={handleAuth}
          isLoading={authLoading}
          error={authError}
        />
      )}

      {screen === "processing" && <ProcessingScreen />}

      {screen === "results" && (
        <div className="echo-scroll-area flex-1 overflow-y-auto overflow-x-hidden">
          <div className="mx-auto max-w-xl">
            <CountReveal
              targetCount={matchCount}
              onAnimationComplete={() => setCountAnimDone(true)}
            />

            {/* Guardrails of Care — safety resources for risk themes */}
            {countAnimDone && currentThemeCategory && (
              <SafetyBanner themeCategory={currentThemeCategory} />
            )}

            {/* Saved anchors — advice lines the user chose to keep for this theme */}
            {countAnimDone && currentThemeCategory && savedAnchors.length > 0 && (
              <SavedAnchorsBanner
                anchors={savedAnchors}
                themeLabel={
                  THEME_DISPLAY_LABELS[currentThemeCategory] ??
                  currentThemeCategory.replace(/_/g, " ")
                }
              />
            )}

            {/* Future You — letter from past self on matching theme */}
            {countAnimDone && futureLetterMatch && <FutureYouBanner letter={futureLetterMatch} />}

            {countAnimDone && similarThoughts.length === 0 && (
              <div className="px-4 py-10 text-center">
                <p className="text-[14px] font-light text-echo-text-soft">
                  No similar thoughts yet.
                </p>
              </div>
            )}
            {countAnimDone && similarThoughts.length > 0 && (
              <ThoughtCardList
                thoughts={similarThoughts}
                onCardTap={handleCardTap}
                onLoadMore={loadMoreThoughts}
                hasMore={hasMoreThoughts}
                isLoadingMore={isLoadingMore}
              />
            )}
          </div>

          {/* FAB to return home */}
          <div className="pointer-events-none sticky bottom-6 z-60 flex justify-center">
            <button
              onClick={() => {
                setScreen("home");
                setThoughtText("");
              }}
              className="pointer-events-auto flex h-[52px] w-[52px] items-center justify-center rounded-full bg-echo-card text-echo-accent shadow-[0_3px_16px_rgba(44,40,37,0.1)] dark:shadow-[0_3px_16px_rgba(0,0,0,0.3)] active:scale-[0.92]"
              aria-label="Return home"
            >
              <Target size={22} />
            </button>
          </div>
        </div>
      )}

      {/* ── Home — stays rendered behind panel overlays so it's visible on slide-back ── */}
      {(screen === "home" || isPanel) && (
        <motion.div
          className="relative flex flex-1 flex-col items-center justify-center"
          animate={{ scale: isPanel ? 0.97 : 1, opacity: isPanel ? 0.65 : 1 }}
          transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
        >
          <EchoLogo
            size={isDesktop ? 200 : 150}
            animate
            presenceLevel={presenceLevelFromCount(presenceCount)}
            onClick={() => {
              hapticTap();
              setInputOpen(true);
            }}
          />
          <p className="mt-7 animate-[fadeIn_1s_ease_0.6s_both] text-[13.5px] font-light tracking-wide text-echo-text-muted">
            tap to share what&apos;s on your mind
          </p>
          {presenceCount > 0 && (
            <>
              <p
                className="mt-2.5 animate-[fadeIn_1.5s_ease_1.2s_both] text-[11.5px] font-light tracking-wide text-echo-text-muted/60"
                data-testid="presence-indicator"
              >
                {demoPresence && "Demo · "}
                {presenceCount} thoughts shared in this space this week
              </p>
            </>
          )}
        </motion.div>
      )}

      {/* ── Panel overlays — slide in from right over home ── */}
      <AnimatePresence>
        {screen === "thoughts" && (
          <motion.div
            key="thoughts"
            className="absolute inset-0 z-40 flex flex-col bg-echo-bg"
            variants={PANEL_VARIANTS}
            initial="initial"
            animate="animate"
            exit="exit"
            transition={PANEL_TRANSITION}
          >
            <HistoryPanel
              thoughts={thoughtHistory}
              onBack={handleBackToHome}
              onResolve={handleResolve}
              onSaveFutureLetter={handleSaveFutureLetter}
              onDelete={handleDeleteThought}
            />
          </motion.div>
        )}

        {screen === "account" && (
          <motion.div
            key="account"
            className="absolute inset-0 z-40 flex flex-col bg-echo-bg"
            variants={PANEL_VARIANTS}
            initial="initial"
            animate="animate"
            exit="exit"
            transition={PANEL_TRANSITION}
          >
            <AccountPanel
              email={userEmail}
              onBack={handleBackToHome}
              onDeleteAccount={handleDeleteAccount}
              onToggleNotifications={(enabled) => {
                setNotificationsEnabled(enabled);
                setNotificationOptIn(enabled);
              }}
              notificationsEnabled={notificationsEnabled}
            />
          </motion.div>
        )}

        {screen === "about" && (
          <motion.div
            key="about"
            className="absolute inset-0 z-40 flex flex-col bg-echo-bg"
            variants={PANEL_VARIANTS}
            initial="initial"
            animate="animate"
            exit="exit"
            transition={PANEL_TRANSITION}
          >
            <AboutPanel onBack={handleBackToHome} onNavigate={handleNavigate} />
          </motion.div>
        )}

        {screen === "privacy" && (
          <motion.div
            key="privacy"
            className="absolute inset-0 z-40 flex flex-col bg-echo-bg"
            variants={PANEL_VARIANTS}
            initial="initial"
            animate="animate"
            exit="exit"
            transition={PANEL_TRANSITION}
          >
            <PrivacyPanel onBack={() => handleNavigate("about")} />
          </motion.div>
        )}

      </AnimatePresence>
    </>
  );

  return (
    <div className="flex min-h-[100dvh] items-center justify-center bg-echo-bg font-sans">
      <div className="relative flex h-[100dvh] w-full flex-col overflow-hidden bg-echo-bg">
        {/* Grain texture */}
        <div
          className="pointer-events-none absolute inset-0 z-[150]"
          style={{
            backgroundImage: `url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.025'/%3E%3C/svg%3E")`,
          }}
        />

        {showTopBar && (
          <div className={`sticky top-0 z-40 flex items-center px-4 pt-3 pb-1 bg-echo-bg `}>
            <HamburgerButton
              isOpen={menuOpen}
              onClick={() => setMenuOpen((prev: boolean) => !prev)}
            />

            {isDesktop && (
              <span className="absolute left-1/2 -translate-x-1/2 font-serif text-sm tracking-[3px] text-echo-text-muted">
                echo
              </span>
            )}
          </div>
        )}


        <AnimatePresence>
          {menuOpen && (
            <MenuOverlay
              mode={isDesktop ? "sidebar" : "fullscreen"}
              onNavigate={setScreen}
              onClose={() => setMenuOpen(false)}
            />
          )}
        </AnimatePresence>

        {/* Content */}
        {renderContent()}

        {notice && (
          <button
            role="alert"
            className="absolute bottom-20 inset-x-4 z-[75] rounded-xl bg-echo-card p-4 text-echo-text shadow-lg"
            onClick={() => setNotice("")}
          >
            {notice} ×
          </button>
        )}

        {/* Thought input */}
        <ThoughtInput
          isOpen={inputOpen && screen === "home"}
          error={submitError}
          value={thoughtText}
          onChange={(text) => {
            setThoughtText(text);
            setSubmitError(false);
          }}
          onSubmit={handleSubmitThought}
          onClose={() => {
            setInputOpen(false);
            setSubmitError(false);
          }}
        />

        {/* Bottom sheet */}
        <BottomSheet
          thought={bottomSheetThought}
          onClose={() => setBottomSheetThought(null)}
          onSaveAnchor={handleSaveAnchor}
          isAnchorSaved={savedAnchors.some((a) => a.message_id === bottomSheetThought?.message_id)}
        />

        {/* Delayed opt-in prompt */}
        <DelayedPromptSheet
          thought={promptThought}
          onDismiss={handlePromptDismiss}
          onResolve={handlePromptResolve}
        />
      </div>
    </div>
  );
}
