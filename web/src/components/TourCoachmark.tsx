import { ArrowLeft, ArrowRight, CheckCircle2, Sparkles, X } from "lucide-react";
import { Button } from "./ui/button";

export interface CoachmarkStepInfo {
  stepNumber: number;
  totalSteps: number;
  title: string;
  actionPrompt: string;
  completedFeedback: string;
}

interface TourCoachmarkProps {
  visible: boolean;
  step: CoachmarkStepInfo;
  interacted: boolean;
  onPrev: () => void;
  onNext: () => void;
  onDismiss: () => void;
}

export function TourCoachmark({
  visible,
  step,
  interacted,
  onPrev,
  onNext,
  onDismiss,
}: TourCoachmarkProps) {
  if (!visible) return null;

  const isFirst = step.stepNumber === 1;
  const isLast = step.stepNumber === step.totalSteps;

  return (
    <aside
      aria-label="Interactive tour guide"
      className="fixed inset-x-3 bottom-3 z-40 sm:inset-x-auto sm:right-5 sm:bottom-5 sm:w-[390px] rounded-2xl border-2 border-primary bg-card p-4 text-card-foreground shadow-2xl"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
            {step.stepNumber}
          </span>
          <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Step {step.stepNumber} of {step.totalSteps} &middot; {step.title}
          </span>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss guide coachmark"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-muted-foreground hover:bg-muted hover:text-foreground cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {interacted ? (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs leading-relaxed text-emerald-950 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-300" aria-hidden="true" />
          <span>{step.completedFeedback}</span>
        </div>
      ) : (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50 p-3 text-xs leading-relaxed text-blue-950 dark:border-blue-800 dark:bg-blue-950 dark:text-blue-100">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <span>{step.actionPrompt}</span>
        </div>
      )}

      <div className="mt-3 flex items-center justify-between gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={onPrev}
          disabled={isFirst}
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back
        </Button>
        <Button size="sm" onClick={onNext}>
          {isLast ? "Open Sandbox" : "Next Step"}
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </aside>
  );
}
