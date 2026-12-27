"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  STAGE_META,
  VERIFICATION_META,
  formatFullDateTime,
  formatTrackedDateCompact,
} from "@/lib/constants";
import type { ApplicationStage, VerificationStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

export function VerificationBadge({
  status,
  withTooltip = true,
  className,
}: {
  status: VerificationStatus;
  withTooltip?: boolean;
  className?: string;
}) {
  const meta = VERIFICATION_META[status];
  const Icon = status === "verified" ? CheckCircle2 : AlertTriangle;

  const badge = (
    <Badge
      variant="outline"
      className={cn(
        "gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium",
        meta.badgeClassName,
        className
      )}
    >
      <Icon className="size-3" />
      <span>{meta.label}</span>
    </Badge>
  );

  if (!withTooltip) return badge;

  return (
    <Tooltip>
      <TooltipTrigger render={<span className="inline-flex" />}>
        {badge}
      </TooltipTrigger>
      <TooltipContent className="max-w-64 text-xs leading-relaxed">
        {meta.description}
      </TooltipContent>
    </Tooltip>
  );
}

export function StageBadge({
  stage,
  trackedAt,
  className,
}: {
  stage: ApplicationStage;
  trackedAt?: string | null;
  className?: string;
}) {
  const meta = STAGE_META[stage];
  const compactDate = trackedAt ? formatTrackedDateCompact(trackedAt) : null;
  const showDate = Boolean(compactDate && compactDate !== "—");

  const badge = (
    <Badge
      variant="outline"
      className={cn(
        "rounded-full px-2 py-0.5 text-[11px] font-medium whitespace-nowrap tabular-nums",
        meta.badgeClassName,
        className
      )}
    >
      {showDate ? `${meta.label} · ${compactDate}` : meta.label}
    </Badge>
  );

  if (!showDate || !trackedAt) return badge;

  return (
    <Tooltip>
      <TooltipTrigger render={<span className="inline-flex" />}>
        {badge}
      </TooltipTrigger>
      <TooltipContent className="text-xs tabular-nums">
        Added {formatFullDateTime(trackedAt)}
      </TooltipContent>
    </Tooltip>
  );
}
