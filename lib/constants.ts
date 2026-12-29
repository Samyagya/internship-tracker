import type {
  ApplicationStage,
  StipendCategory,
  VerificationStatus,
} from "@/lib/types";

export const STANDARDIZED_DOMAINS = [
  "Engineering / SWE",
  "Data / AI / ML",
  "Security",
  "Hardware",
  "Mechanical / Core",
  "Finance / Quant",
  "Product",
  "Design / UI-UX",
  "Marketing",
  "Sales / BizDev",
  "Operations",
  "HR / Recruiting",
  "Content / Media",
  "Legal",
  "Healthcare / Bio",
  "Consulting",
  "Research",
  "Other",
] as const;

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

export function formatTrackedDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function formatTrackedDateCompact(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const sameYear = date.getFullYear() === new Date().getFullYear();
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(sameYear ? {} : { year: "numeric" }),
  });
}

export function formatFullDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatRelativeTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const diffSeconds = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSeconds < 60) return "just now";
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays}d ago`;
  const diffWeeks = Math.floor(diffDays / 7);
  if (diffDays < 30) return `${diffWeeks}w ago`;
  const diffMonths = Math.floor(diffDays / 30);
  if (diffDays < 365) return `${diffMonths}mo ago`;
  const diffYears = Math.floor(diffDays / 365);
  return `${diffYears}y ago`;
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

const NOT_REVEALED_STIPEND_PATTERN =
  /^(?:n\/?a|not\s+(?:disclosed|specified|listed|revealed|mentioned|available|provided)|undisclosed|unspecified|unknown|tbd|tba|none|nil|varies(?:\s*\([^)]*\))?|variable|depends|competitive|[-–—?]+)$/i;

const UNPAID_KEYWORD_PATTERN =
  /\b(?:unpaid|volunteer|no\s+(?:stipend|pay|compensation)|without\s+stipend|zero\s+stipend|non[- ]?paid|credit\s+only)\b/i;

const ZERO_AMOUNT_PATTERN =
  /^(?:[$₹€£]|\b(?:usd|inr|eur|gbp|rs\.?))\s*0+(?:[.,]0+)?(?![\d.,]*[1-9])(?:\s*(?:\/.*|per\s+.*|month|mo|week|wk|yr|year|hr|hour|total|stipend))?$/i;

const PAID_STIPEND_PATTERN =
  /[1-9]|[$₹€£]|\b(?:usd|inr|eur|gbp|rs\.?|paid|stipend|salary|compensation)\b/i;

export function getStipendCategory(
  stipend: string | null | undefined
): StipendCategory {
  const normalized = stipend?.trim() ?? "";
  if (!normalized || NOT_REVEALED_STIPEND_PATTERN.test(normalized)) {
    return "not_revealed";
  }
  if (
    UNPAID_KEYWORD_PATTERN.test(normalized) ||
    ZERO_AMOUNT_PATTERN.test(normalized)
  ) {
    return "unpaid";
  }
  if (PAID_STIPEND_PATTERN.test(normalized)) {
    return "paid";
  }
  return "not_revealed";
}

const CITY_ALIAS_RULES: readonly [string, RegExp][] = [
  ["Remote", /\b(?:remote|work\s+from\s+home|wfh|distributed|anywhere)\b/i],
  ["Bengaluru", /\b(?:bengaluru|bangalore|bangaluru|blr)\b/i],
  ["Mumbai", /\b(?:mumbai|bombay|navi\s+mumbai|thane|bom)\b/i],
  ["Pune", /\b(?:pune|poona|pnq)\b/i],
  ["Gurugram", /\b(?:gurugram|gurgaon|ggn)\b/i],
  ["Noida", /\b(?:greater\s+noida|noida)\b/i],
  ["Delhi", /\b(?:new\s+delhi|delhi\s+ncr|delhi|ncr)\b/i],
  ["Hyderabad", /\b(?:hyderabad|secunderabad|cyberabad|hyd)\b/i],
  ["Chennai", /\b(?:chennai|madras|maa)\b/i],
  ["Kolkata", /\b(?:kolkata|calcutta|ccu)\b/i],
  ["Ahmedabad", /\b(?:ahmedabad|gandhinagar)\b/i],
  ["Kochi", /\b(?:kochi|cochin|ernakulam)\b/i],
  ["Jaipur", /\bjaipur\b/i],
  ["Indore", /\bindore\b/i],
  ["Chandigarh", /\b(?:chandigarh|mohali|panchkula)\b/i],
  ["Coimbatore", /\bcoimbatore\b/i],
  ["Thiruvananthapuram", /\b(?:thiruvananthapuram|trivandrum)\b/i],
];

const MORE_SUFFIX_RE = /\s*\+\d+\s+more\b/gi;
const STATE_OR_COUNTRY_SUFFIX_RE =
  /,\s*(?:india|in|karnataka|ka|maharashtra|mh|haryana|hr|uttar\s+pradesh|up|delhi|dl|telangana|ts|tg|tamil\s+nadu|tn|west\s+bengal|wb|gujarat|gj|kerala|kl|rajasthan|rj|madhya\s+pradesh|mp|punjab|pb|odisha|or|andhra\s+pradesh|ap)\b/gi;

export function normalizeCityName(raw: string): string {
  const stripped = raw
    .replace(MORE_SUFFIX_RE, "")
    .replace(/[\(\[].*?[\)\]]/g, " ")
    .replace(STATE_OR_COUNTRY_SUFFIX_RE, "")
    .replace(/\s+/g, " ")
    .trim();
  if (!stripped) return "Unspecified";

  for (const [canonical, pattern] of CITY_ALIAS_RULES) {
    if (canonical === "Remote") continue;
    if (pattern.test(stripped)) return canonical;
  }
  if (CITY_ALIAS_RULES[0][1].test(stripped)) return "Remote";

  const firstClause = stripped.split(",")[0].trim();
  return firstClause || stripped;
}

export function getCityBuckets(location: string | null | undefined): string[] {
  const raw = location?.trim() ?? "";
  if (!raw) return ["Unspecified"];

  const cleaned = raw.replace(MORE_SUFFIX_RE, "").trim();
  if (!cleaned) return ["Unspecified"];

  const buckets = new Set<string>();
  const hasRemote = CITY_ALIAS_RULES[0][1].test(cleaned);

  // Split multi-city strings on separators like "/" or ";" or "|", then check aliases.
  const segments = cleaned
    .split(/\s*[;/|]\s*/)
    .map((s) => s.trim())
    .filter(Boolean);

  for (const segment of segments) {
    let matchedAlias = false;
    for (const [canonical, pattern] of CITY_ALIAS_RULES) {
      if (canonical === "Remote") continue;
      if (pattern.test(segment)) {
        buckets.add(canonical);
        matchedAlias = true;
      }
    }
    if (!matchedAlias && !CITY_ALIAS_RULES[0][1].test(segment)) {
      const normalized = normalizeCityName(segment);
      if (normalized && normalized !== "Remote") {
        buckets.add(normalized);
      }
    }
  }

  if (hasRemote) {
    buckets.add("Remote");
  }

  return buckets.size > 0 ? Array.from(buckets) : ["Unspecified"];
}
