export type ParsedEmailStatus = "shortlisted" | "rejected";
export type ParseMethod = "regex" | "ollama" | "hybrid" | "none";

export interface EmailCandidate {
  applicationId: string;
  internshipId: string;
  company: string;
  role: string;
}

export interface EmailParseResult {
  status: ParsedEmailStatus | null;
  matchedApplicationId: string | null;
  matchedCompany: string | null;
  method: ParseMethod;
  confidence: "high" | "medium" | "low";
  reason: string;
  ollamaUsed: boolean;
  ollamaAvailable?: boolean;
}

const REJECTION_PATTERNS: { label: string; regex: RegExp }[] = [
  {
    label: "not moving forward",
    regex:
      /\b(?:not|no longer|won['’]?t be|will not be|unable to|cannot|can['’]?t)\s+(?:be\s+)?(?:moving|move)\s+forward\b/i,
  },
  {
    label: "regret to inform",
    regex: /\bregret\s+to\s+inform\b/i,
  },
  {
    label: "decided not to proceed",
    regex:
      /\bdecided\s+(?:not\s+to|against)\s+(?:move|moving|proceed|proceeding|pursue|pursuing)\b/i,
  },
  {
    label: "not selected",
    regex:
      /\b(?:not\s+been\s+selected|not\s+selected|not\s+shortlisted|wasn['’]?t\s+selected)\b/i,
  },
  {
    label: "other candidates",
    regex:
      /\b(?:proceed|moving\s+forward|move\s+forward)\s+with\s+(?:other|another|more\s+qualified)\s+candidate/i,
  },
  {
    label: "closer match / better align",
    regex:
      /\b(?:more\s+closely\s+(?:match|align)|better\s+(?:match|align|fit))\b/i,
  },
  {
    label: "position filled / closed",
    regex:
      /\b(?:position|role|internship|opening)\s+(?:has\s+been\s+)?(?:filled|closed|cancelled|canceled)\b/i,
  },
  {
    label: "application declined / rejected",
    regex:
      /\b(?:application\s+(?:has\s+been\s+)?(?:declined|rejected|unsuccessful)|we\s+are\s+unable\s+to\s+offer)\b/i,
  },
  {
    label: "unfortunately",
    regex: /\bunfortunately\b/i,
  },
  {
    label: "cannot proceed",
    regex:
      /\b(?:won['’]?t|will\s+not|cannot|can['’]?t|unable\s+to)\s+(?:be\s+able\s+to\s+)?(?:proceed|advance|continue|invite)\b/i,
  },
  {
    label: "rejection",
    regex: /\b(?:rejected|rejection|turned\s+down|pass\s+on\s+your\s+application)\b/i,
  },
];

const SHORTLISTED_PATTERNS: { label: string; regex: RegExp }[] = [
  {
    label: "shortlisted",
    regex: /\bshortlisted\b/i,
  },
  {
    label: "invite to interview",
    regex:
      /\b(?:pleased|excited|happy|glad|like|love)\s+to\s+invite\s+you\b/i,
  },
  {
    label: "schedule an interview",
    regex:
      /\b(?:schedule|book|set\s+up|arrange)\s+(?:an?\s+|your\s+)?(?:interview|call|chat|screen|screening|assessment)\b/i,
  },
  {
    label: "next round / stage",
    regex:
      /\b(?:next\s+(?:round|stage|step|steps|phase)|advanced\s+to|selected\s+(?:for|to\s+move|to\s+proceed)|progressed\s+to)\b/i,
  },
  {
    label: "moving forward",
    regex: /\b(?:moving|move)\s+forward\s+with\s+(?:you|your\s+application)\b/i,
  },
  {
    label: "online assessment",
    regex:
      /\b(?:online\s+assessment|coding\s+(?:challenge|test|assessment)|technical\s+(?:interview|screen|assessment)|take[- ]home\s+(?:assignment|test|challenge)|hackerrank|codesignal|codility|oa\s+link)\b/i,
  },
  {
    label: "congratulations on advancing",
    regex: /\bcongratulations\b/i,
  },
  {
    label: "interview invitation",
    regex: /\binterview\s+(?:invitation|invite|request|details|slot|slots)\b/i,
  },
];

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function normalizeText(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function detectStatus(text: string): {
  status: ParsedEmailStatus | null;
  label: string | null;
} {
  // Check rejection patterns first so phrases like
  // "Unfortunately, we will not be moving forward" never match shortlisted.
  for (const pattern of REJECTION_PATTERNS) {
    if (pattern.regex.test(text)) {
      return { status: "rejected", label: pattern.label };
    }
  }

  for (const pattern of SHORTLISTED_PATTERNS) {
    if (pattern.regex.test(text)) {
      return { status: "shortlisted", label: pattern.label };
    }
  }

  return { status: null, label: null };
}

function scoreRoleOverlap(normalizedEmail: string, role: string): number {
  const stopWords = new Set([
    "intern",
    "internship",
    "summer",
    "winter",
    "fall",
    "spring",
    "2025",
    "2026",
    "2027",
    "2028",
    "the",
    "and",
    "for",
    "with",
  ]);
  const tokens = normalizeText(role)
    .split(" ")
    .filter((t) => t.length >= 2 && !stopWords.has(t));
  if (tokens.length === 0) return 0;

  let hits = 0;
  for (const token of tokens) {
    const tokenRegex = new RegExp(`\\b${escapeRegex(token)}\\b`, "i");
    if (tokenRegex.test(normalizedEmail)) hits += 1;
  }
  return hits;
}

function matchCandidate(
  text: string,
  candidates: EmailCandidate[]
): EmailCandidate | null {
  if (candidates.length === 0) return null;

  const normalizedEmail = normalizeText(text);
  const scored: { candidate: EmailCandidate; score: number }[] = [];

  for (const candidate of candidates) {
    const rawCompany = candidate.company.trim();
    if (!rawCompany) continue;

    const normalizedCompany = normalizeText(rawCompany);
    let companyScore = 0;

    // Exact word-boundary match on raw or normalized company name
    const rawRegex = new RegExp(
      `(^|[^a-z0-9])${escapeRegex(rawCompany)}([^a-z0-9]|$)`,
      "i"
    );
    const normRegex = normalizedCompany
      ? new RegExp(`\\b${escapeRegex(normalizedCompany)}\\b`, "i")
      : null;

    if (rawRegex.test(text)) {
      companyScore = 100 + rawCompany.length;
    } else if (normRegex && normRegex.test(normalizedEmail)) {
      companyScore = 80 + normalizedCompany.length;
    } else {
      // Handle e.g. "Acme Inc." / "Acme Corp" matching "Acme"
      const strippedCompany = normalizedCompany
        .replace(/\b(inc|llc|ltd|corp|corporation|co|technologies|labs|group|software)\b/g, "")
        .trim();
      if (strippedCompany.length >= 3) {
        const strippedRegex = new RegExp(
          `\\b${escapeRegex(strippedCompany)}\\b`,
          "i"
        );
        if (strippedRegex.test(normalizedEmail)) {
          companyScore = 60 + strippedCompany.length;
        }
      }
    }

    if (companyScore > 0) {
      const roleScore = scoreRoleOverlap(normalizedEmail, candidate.role) * 5;
      scored.push({ candidate, score: companyScore + roleScore });
    }
  }

  if (scored.length === 0) return null;
  scored.sort((a, b) => b.score - a.score);
  return scored[0].candidate;
}

export function parseEmailWithRegex(
  emailText: string,
  candidates: EmailCandidate[]
): EmailParseResult {
  const trimmed = emailText.trim();
  if (!trimmed) {
    return {
      status: null,
      matchedApplicationId: null,
      matchedCompany: null,
      method: "none",
      confidence: "low",
      reason: "Email text is empty.",
      ollamaUsed: false,
    };
  }

  const { status, label } = detectStatus(trimmed);
  const matched = matchCandidate(trimmed, candidates);

  if (status && matched) {
    return {
      status,
      matchedApplicationId: matched.applicationId,
      matchedCompany: matched.company,
      method: "regex",
      confidence: "high",
      reason: `Matched "${label}" and company "${matched.company}" via regex.`,
      ollamaUsed: false,
    };
  }

  if (status && !matched) {
    return {
      status,
      matchedApplicationId: null,
      matchedCompany: null,
      method: "regex",
      confidence: "medium",
      reason: `Detected ${status} ("${label}"), but no tracked company matched.`,
      ollamaUsed: false,
    };
  }

  if (!status && matched) {
    return {
      status: null,
      matchedApplicationId: matched.applicationId,
      matchedCompany: matched.company,
      method: "regex",
      confidence: "medium",
      reason: `Matched company "${matched.company}", but status phrase was unclear.`,
      ollamaUsed: false,
    };
  }

  return {
    status: null,
    matchedApplicationId: null,
    matchedCompany: null,
    method: "none",
    confidence: "low",
    reason: "Could not confidently match status or company with regex.",
    ollamaUsed: false,
  };
}
