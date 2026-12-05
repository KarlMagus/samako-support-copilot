import { useEffect, useState } from "react";
import {
  BookOpen,
  Code2,
  Compass,
  FileText,
  FlaskConical,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Button } from "./components/ui/button";
import { Badge } from "./components/ui/badge";
import { WelcomeModal } from "./components/WelcomeModal";
import { GuidedTour } from "./components/GuidedTour";
import { InteractiveSandbox } from "./components/InteractiveSandbox";
import { ExecutiveOverview } from "./components/ExecutiveOverview";
import {
  UnderTheHoodDrawer,
  type UnderTheHoodPayload,
} from "./components/UnderTheHoodDrawer";
import { OPPORTUNITY_CANDIDATES } from "./data/frozenFixtures";
import { isPortfolioMode } from "./lib/portfolioMode";

type TabId = "tour" | "sandbox" | "overview";

const INITIAL_DRAWER_CONTEXT: UnderTheHoodPayload = {
  title: "Scene 1: Opportunity Map (#1 Support)",
  subtitle:
    "Scored 1-5 on Impact, Effort (5 = easiest), and Risk (5 = lowest risk). Max score 15.",
  executionMode:
    "Structured opportunity scoring matrix synced directly from docs/opportunity-map.md.",
  pipelineSteps: [
    {
      step: "1. Business Discovery",
      status: "passed",
      detail:
        "6 candidate automations scored across Support, Product, Ops, Marketing, and Finance.",
    },
    {
      step: "2. Ownership & Risk Check",
      status: "passed",
      detail: "Low risk with human-in-the-loop review and dry-run outbound mode.",
    },
  ],
  jsonPayload: {
    selected_candidate: OPPORTUNITY_CANDIDATES[0],
    total_candidates: OPPORTUNITY_CANDIDATES.length,
  },
  sourceFiles: ["docs/opportunity-map.md", "docs/opportunity-map.pdf"],
};

function readInitialTheme(): "light" | "dark" {
  if (typeof window === "undefined") return "light";
  const params = new URLSearchParams(window.location.search);
  if (params.get("theme") === "dark") return "dark";
  if (params.get("theme") === "light") return "light";
  const saved = window.localStorage.getItem("samako_demo_theme");
  return saved === "dark" ? "dark" : "light";
}

function readSourceRef(): string | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  const src = params.get("src");
  if (src) {
    window.sessionStorage.setItem("samako_demo_src", src);
    return src;
  }
  return window.sessionStorage.getItem("samako_demo_src");
}

export default function App() {
  const portfolioMode = isPortfolioMode();
  const [theme, setTheme] = useState<"light" | "dark">(readInitialTheme);
  const [activeTab, setActiveTab] = useState<TabId>("tour");
  const [welcomeOpen, setWelcomeOpen] = useState<boolean>(() => {
    if (typeof window === "undefined") return true;
    const params = new URLSearchParams(window.location.search);
    if (params.get("modal") === "0") return false;
    return true;
  });
  const [coachmarkVisible, setCoachmarkVisible] = useState<boolean>(true);
  const [drawerOpen, setDrawerOpen] = useState<boolean>(false);
  const [drawerContext, setDrawerContext] = useState<UnderTheHoodPayload>(
    INITIAL_DRAWER_CONTEXT
  );
  const [sourceRef] = useState<string | null>(readSourceRef);

  useEffect(() => {
    if (portfolioMode) {
      document.title = "Cross-Lingual (NL/DE/EN) Customer Support Copilot";
    }
  }, [portfolioMode]);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    window.localStorage.setItem("samako_demo_theme", theme);
  }, [theme]);

  const handleStartTour = () => {
    setWelcomeOpen(false);
    setActiveTab("tour");
    setCoachmarkVisible(true);
  };

  const handleExploreFreely = () => {
    setWelcomeOpen(false);
    setCoachmarkVisible(false);
  };

  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-background text-foreground">
      {/* Top Sticky Header */}
      <header className="sticky top-0 z-30 border-b border-border bg-card/95 backdrop-blur-xs">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-primary text-primary-foreground">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm sm:text-base font-bold tracking-tight text-foreground">
                  {portfolioMode ? "Cross-Lingual (NL/DE/EN) Customer Support Copilot" : "Samako Support Copilot"}
                </h1>
                <Badge variant="success" className="hidden sm:inline-flex">
                  Synthetic Demo &middot; Dry-Run Only
                </Badge>
              </div>
              <p className="text-[11px] text-muted-foreground">
                AI Automation Proof-of-Work by Ishraq Ahmad
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setWelcomeOpen(true)}
            >
              <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Start Guide</span>
            </Button>

            <Button
              variant="secondary"
              size="sm"
              onClick={() => setDrawerOpen(true)}
            >
              <Code2 className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Under the Hood</span>
            </Button>

            <button
              type="button"
              onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
              className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-border bg-card text-foreground hover:bg-muted cursor-pointer"
            >
              {theme === "light" ? (
                <Moon className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Sun className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Main 3-Tab Shell */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pt-5">
        <Tabs
          value={activeTab}
          onValueChange={(v) => setActiveTab(v as TabId)}
          className="space-y-5"
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <TabsList>
              <TabsTrigger value="tour">
                <Compass className="h-4 w-4" aria-hidden="true" />
                <span>60-Sec Guided Tour</span>
              </TabsTrigger>
              <TabsTrigger value="sandbox">
                <FlaskConical className="h-4 w-4" aria-hidden="true" />
                <span>Interactive Sandbox</span>
              </TabsTrigger>
              <TabsTrigger value="overview">
                <FileText className="h-4 w-4" aria-hidden="true" />
                <span>1-Page Overview</span>
              </TabsTrigger>
            </TabsList>

            {activeTab === "tour" && !coachmarkVisible && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setCoachmarkVisible(true)}
                className="self-start sm:self-auto"
              >
                Show Coachmark
              </Button>
            )}
          </div>

          <TabsContent value="tour">
            <GuidedTour
              coachmarkVisible={coachmarkVisible}
              onDismissCoachmark={() => setCoachmarkVisible(false)}
              onJumpToSandbox={() => setActiveTab("sandbox")}
              onJumpToOverview={() => setActiveTab("overview")}
              onSyncUnderTheHood={setDrawerContext}
            />
          </TabsContent>

          <TabsContent value="sandbox">
            <InteractiveSandbox onSyncUnderTheHood={setDrawerContext} />
          </TabsContent>

          <TabsContent value="overview">
            <ExecutiveOverview />
          </TabsContent>
        </Tabs>
      </main>

      {/* Footer */}
      <footer className="border-t border-border bg-card/60 py-4 text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 sm:flex-row sm:items-center sm:justify-between">
          <span>
            {portfolioMode
              ? "Independent reference build using synthetic data only. Backend frozen at "
              : "Independent technical proof-of-work using synthetic data only (not affiliated with Samako). Backend frozen at "}
            <code>v2.1-frozen</code>.
          </span>
          {sourceRef && (
            <span className="font-mono text-[11px]">ref: {sourceRef}</span>
          )}
        </div>
      </footer>

      <WelcomeModal
        open={welcomeOpen}
        onOpenChange={setWelcomeOpen}
        sourceRef={sourceRef}
        onStartTour={handleStartTour}
        onExploreFreely={handleExploreFreely}
      />

      <UnderTheHoodDrawer
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
        context={drawerContext}
      />
    </div>
  );
}
