"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { STAGE_META, VERIFICATION_META } from "@/lib/constants";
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
  className,
}: {
  stage: ApplicationStage;
  className?: string;
}) {
  const meta = STAGE_META[stage];
  return (
    <Badge
      variant="outline"
      className={cn(
        "rounded-full px-2 py-0.5 text-[11px] font-medium",
        meta.badgeClassName,
        className
      )}
    >
      {meta.label}
    </Badge>
  );
}
