import type { ApplicationStage, VerificationStatus } from "@/lib/types";

export const APPLICATION_STAGES: {
  value: ApplicationStage;
  label: string;
  badgeClassName: string;
}[] = [
  {
    value: "saved",
    label: "Saved",
    badgeClassName:
      "border-slate-200 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200",
  },
  {
    value: "applied",
    label: "Applied",
    badgeClassName:
      "border-sky-200 bg-sky-50 text-sky-800 dark:border-sky-800 dark:bg-sky-950/60 dark:text-sky-200",
  },
  {
    value: "shortlisted",
    label: "Shortlisted",
    badgeClassName:
      "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200",
  },
  {
    value: "offer",
    label: "Offer",
    badgeClassName:
      "border-indigo-200 bg-indigo-50 text-indigo-800 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-200",
  },
  {
    value: "rejected",
    label: "Rejected",
    badgeClassName:
      "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200",
  },
];

export const STAGE_META: Record<
  ApplicationStage,
  { label: string; badgeClassName: string }
> = Object.fromEntries(
  APPLICATION_STAGES.map((item) => [
    item.value,
    { label: item.label, badgeClassName: item.badgeClassName },
  ])
) as Record<ApplicationStage, { label: string; badgeClassName: string }>;

export const VERIFICATION_META: Record<
  VerificationStatus,
  { label: string; description: string; badgeClassName: string }
> = {
  verified: {
    label: "Verified",
    description:
      "Link returned HTTP 200 and matched a company career page or known ATS (Greenhouse, Lever, Ashby, Workday).",
    badgeClassName:
      "border-emerald-200/90 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-200",
  },
  not_verified: {
    label: "Not Verified",
    description:
      "Link could not be automatically confirmed or timed out. Double-check the destination before applying.",
    badgeClassName:
      "border-amber-200/90 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200",
  },
};

export function getSourceRepoUrl(sourceRepo: string): string {
  const trimmed = sourceRepo.trim();
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }
  return `https://github.com/${trimmed.replace(/^\/+/, "")}`;
}

export function getCompanyHostname(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

const MONTH_ORDER: Record<string, number> = {
  january: 1,
  jan: 1,
  february: 2,
  feb: 2,
  march: 3,
  mar: 3,
  april: 4,
  apr: 4,
  may: 5,
  june: 6,
  jun: 6,
  july: 7,
  jul: 7,
  august: 8,
  aug: 8,
  september: 9,
  sept: 9,
  sep: 9,
  october: 10,
  oct: 10,
  november: 11,
  nov: 11,
  december: 12,
  dec: 12,
};

export function getMonthSortOrder(monthText: string): number {
  const tokens = monthText.toLowerCase().match(/[a-z]+/g);
  if (!tokens) return 99;
  for (const token of tokens) {
    if (token in MONTH_ORDER) {
      return MONTH_ORDER[token];
    }
  }
  return 99;
}
