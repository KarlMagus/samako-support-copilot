import { Code2, ExternalLink, FileCode2, ShieldCheck } from "lucide-react";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
} from "./ui/sheet";
import { Badge } from "./ui/badge";
import { REPO_BASE_URL } from "../data/frozenFixtures";

export interface UnderTheHoodPayload {
  title: string;
  subtitle: string;
  executionMode: string;
  pipelineSteps: Array<{ step: string; status: "passed" | "blocked" | "skipped"; detail: string }>;
  jsonPayload: Record<string, unknown>;
  sourceFiles: string[];
}

interface UnderTheHoodDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  context: UnderTheHoodPayload;
}

export function UnderTheHoodDrawer({
  open,
  onOpenChange,
  context,
}: UnderTheHoodDrawerProps) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent>
        <div className="space-y-5">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <Code2 className="h-4 w-4 text-primary" aria-hidden="true" />
              <Badge variant="info">Technical Internals</Badge>
            </div>
            <SheetTitle className="text-lg font-bold text-foreground">
              {context.title}
            </SheetTitle>
            <SheetDescription className="text-xs leading-relaxed text-muted-foreground">
              {context.subtitle}
            </SheetDescription>
          </div>

          <div className="rounded-xl border border-border bg-muted/60 p-3 text-xs leading-relaxed text-foreground">
            <div className="flex items-center gap-2 font-semibold">
              <ShieldCheck className="h-4 w-4 text-primary shrink-0" aria-hidden="true" />
              <span>Execution Transparency</span>
            </div>
            <p className="mt-1 text-muted-foreground">{context.executionMode}</p>
          </div>

          <div className="space-y-2">
            <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Pipeline Trace
            </h3>
            <div className="space-y-2">
              {context.pipelineSteps.map((s) => (
                <div
                  key={s.step}
                  className="rounded-lg border border-border bg-card p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-foreground">{s.step}</span>
                    <Badge
                      variant={
                        s.status === "blocked"
                          ? "rule"
                          : s.status === "skipped"
                            ? "neutral"
                            : "success"
                      }
                    >
                      {s.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">{s.detail}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Exact Source Files in Repository (v2.1-frozen)
            </h3>
            <div className="flex flex-wrap gap-2">
              {context.sourceFiles.map((file) => (
                <a
                  key={file}
                  href={`${REPO_BASE_URL}/blob/main/${file}`}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg border border-border bg-muted px-2.5 py-1 text-xs font-medium text-foreground hover:border-primary"
                >
                  <FileCode2 className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  <span>{file}</span>
                  <ExternalLink className="h-3 w-3 text-muted-foreground" aria-hidden="true" />
                </a>
              ))}
            </div>
          </div>

          <div className="space-y-2">
            <h3 className="text-xs font-bold uppercase tracking-wide text-muted-foreground">
              Structured State / Payload JSON
            </h3>
            <pre className="overflow-x-auto rounded-xl border border-slate-700 bg-slate-950 p-3.5 text-xs leading-relaxed text-slate-100">
              {JSON.stringify(context.jsonPayload, null, 2)}
            </pre>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
