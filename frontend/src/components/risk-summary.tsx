"use client";

import { AlertTriangle, FileText, Info } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

interface RiskSummaryProps {
  summaryText: string;
  notice: string | null;
  clampNotice: string | null;
}

export function RiskSummary({
  summaryText,
  notice,
  clampNotice,
}: RiskSummaryProps) {
  return (
    <div className="space-y-2">
      <Card className="border-border/80 border-l-2 border-l-sky-500 bg-gradient-to-r from-sky-500/[0.06] via-card to-card shadow-xs">
        <CardContent className="flex items-start gap-3 py-3.5">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-border bg-muted/60">
            <FileText className="h-3.5 w-3.5 text-sky-500" />
          </div>
          <div className="space-y-1">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Synthèse risque gérant
            </p>
            <p className="text-sm leading-relaxed text-foreground">
              {summaryText}
            </p>
          </div>
        </CardContent>
      </Card>

      {(notice || clampNotice) && (
        <div className="flex flex-col gap-1.5">
          {clampNotice && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-md border border-sky-500/30 bg-sky-500/10 px-3 py-2 text-xs text-sky-800 dark:text-sky-200"
            >
              <Info className="h-4 w-4 shrink-0 text-sky-500" />
              <span>{clampNotice}</span>
            </div>
          )}
          {notice && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-800 dark:text-amber-200"
            >
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500" />
              <span>{notice}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
