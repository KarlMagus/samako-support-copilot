import { ArrowRight, Compass, Globe, ShieldCheck, BarChart3 } from "lucide-react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "./ui/dialog";
import { Button } from "./ui/button";
import { Badge } from "./ui/badge";
import { isPortfolioMode } from "../lib/portfolioMode";

interface WelcomeModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sourceRef: string | null;
  onStartTour: () => void;
  onExploreFreely: () => void;
}

function formatGreeting(sourceRef: string | null, portfolioMode: boolean): string {
  if (portfolioMode) return "Cross-Lingual (NL/DE/EN) Customer Support Copilot";
  if (!sourceRef) return "Welcome to the Samako Support Copilot walkthrough";
  const key = sourceRef.trim().toLowerCase();
  if (key === "founder" || key === "ceo") {
    return "Hi there - built as a 60-second executive walkthrough for Samako";
  }
  if (key === "hr" || key === "recruiter" || key === "talent") {
    return "Welcome - a 60-second interactive proof-of-work for the AI Automation role";
  }
  const clean = sourceRef.replace(/[^a-zA-Z0-9 _-]/g, "").slice(0, 32);
  return clean
    ? `Welcome, ${clean} - 60-second Samako Support Copilot walkthrough`
    : "Welcome to the Samako Support Copilot walkthrough";
}

export function WelcomeModal({
  open,
  onOpenChange,
  sourceRef,
  onStartTour,
  onExploreFreely,
}: WelcomeModalProps) {
  const portfolioMode = isPortfolioMode();
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="p-6 sm:p-7">
        <div className="space-y-5">
          <div className="space-y-2 pr-8">
            <Badge variant="info">Zero-Login Interactive Proof-of-Work</Badge>
            <DialogTitle className="text-xl sm:text-2xl leading-snug">
              {formatGreeting(sourceRef, portfolioMode)}
            </DialogTitle>
            <DialogDescription className="text-sm sm:text-base leading-relaxed">
              {portfolioMode ? (
                <>
                  Built by <strong>Ishraq Ahmad</strong>. This interactive system demonstrates how to
                  scope high-ROI automation candidates across e-commerce departments, pair n8n
                  orchestration with sub-millisecond Python safety gates, ground NL/DE/EN customer
                  replies in verified policies, and audit a frozen 30-ticket evaluation run honestly.
                </>
              ) : (
                <>
                  Built by <strong>Ishraq Ahmad</strong> for Samako&apos;s AI Automation Specialist
                  role. Instead of only sending a CV, this interactive demo shows how I scope
                  opportunities across departments, ship safe multilingual AI workflows, and
                  measure real failures honestly. All tickets and policies shown here are synthetic.
                </>
              )}
            </DialogDescription>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-border bg-muted/60 p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <Globe className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                <span>Review Any Language</span>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Review Dutch or German replies in English with verified order numbers, EUR
                amounts, and highlighted policy lines.
              </p>
            </div>

            <div className="rounded-xl border border-border bg-muted/60 p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <ShieldCheck className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                <span>Instant Safety Stops</span>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Chemical-mixing questions and known manipulation tricks stop in under 1 ms
                with zero AI tokens and go straight to a human.
              </p>
            </div>

            <div className="rounded-xl border border-border bg-muted/60 p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 text-sm font-semibold text-foreground">
                <BarChart3 className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
                <span>Honest Frozen Eval</span>
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                Tested on 30 unseen synthetic tickets (9/9 safety escalated, $0.00025/ticket)
                with every real miss documented alongside its fix.
              </p>
            </div>
          </div>

          <div className="flex flex-col-reverse gap-2.5 pt-1 sm:flex-row sm:items-center sm:justify-end">
            <Button variant="outline" onClick={onExploreFreely} className="w-full sm:w-auto">
              <Compass className="h-4 w-4" aria-hidden="true" />
              Skip &amp; Explore Freely
            </Button>
            <Button onClick={onStartTour} size="lg" className="w-full sm:w-auto">
              Start 60-Second Guided Tour
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
