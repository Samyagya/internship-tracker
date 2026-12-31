export type VerificationStatus = "verified" | "not_verified";
export type InternshipStatus = "open" | "closed";
export type SourceType = "general" | "startup";
export type StipendCategory = "paid" | "unpaid" | "not_revealed";
export type ApplicationStage =
  | "saved"
  | "applied"
  | "shortlisted"
  | "rejected"
  | "offer";

export interface Internship {
  id: string;
  company: string;
  role: string;
  domain: string | null;
  location: string;
  stipend: string | null;
  jd_summary: string | null;
  apply_url: string;
  source_repo: string;
  source_type: SourceType;
  verification_status: VerificationStatus;
  status: InternshipStatus;
  posted_at: string | null;
  effective_posted_at?: string;
  created_at: string;
}

export interface Application {
  id: string;
  internship_id: string;
  stage: ApplicationStage;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface HistoricalCycle {
  id: string;
  company: string;
  typical_open_month: string;
  domain: string | null;
  careers_url: string | null;
  notes: string | null;
}

export interface DismissedInternship {
  apply_url: string;
  company: string | null;
  title: string | null;
  dismissed_at: string;
}
