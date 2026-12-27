import { createHash, timingSafeEqual } from "node:crypto";
import {
  parseEmailWithRegex,
  type EmailCandidate,
  type ParsedEmailStatus,
} from "@/lib/email-parser";
import { getSupabaseClient } from "@/lib/supabase";

export type GmailWebhookAction =
  | "processing"
  | "updated_application"
  | "inserted_application"
  | "pending_unmatched"
  | "ignored_no_status";

export interface GmailWebhookPayload {
  message_id: string;
  from: string;
  subject: string;
  date: string | null;
  body: string;
}

export interface GmailWebhookEventRecord {
  message_id: string;
  matched: boolean;
  detected_status: ParsedEmailStatus | null;
  detected_company: string | null;
  action: GmailWebhookAction;
  application_id: string | null;
  internship_id: string | null;
}

export interface GmailWebhookResponseBody {
  ok: true;
  matched: boolean;
  status: ParsedEmailStatus | null;
  company: string | null;
  message_id: string;
  duplicate?: true;
}

export interface GmailWebhookStore {
  claimEvent(event: {
    message_id: string;
    sender: string | null;
    subject: string | null;
    email_date: string | null;
  }): Promise<
    | { claimed: true }
    | { claimed: false; existing: GmailWebhookEventRecord }
  >;
  releaseClaim(messageId: string): Promise<void>;
  finalizeEvent(event: {
    message_id: string;
    detected_company: string | null;
    detected_status: ParsedEmailStatus | null;
    matched: boolean;
    action: Exclude<GmailWebhookAction, "processing">;
    application_id: string | null;
    internship_id: string | null;
  }): Promise<void>;
  listTrackedCandidates(): Promise<EmailCandidate[]>;
  listInternshipCandidates(): Promise<EmailCandidate[]>;
  updateApplicationStage(
    applicationId: string,
    stage: ParsedEmailStatus
  ): Promise<void>;
  insertApplication(
    internshipId: string,
    stage: ParsedEmailStatus,
    notes: string | null
  ): Promise<{ id: string }>;
}

const MAX_HEADER_LENGTH = 500;
const MAX_MESSAGE_ID_LENGTH = 255;
const MAX_BODY_LENGTH = 50_000;
const INTERNSHIPS_BATCH_SIZE = 1000;

export function verifyWebhookSecret(
  providedSecret: string | null | undefined,
  expectedSecret: string | null | undefined
): boolean {
  if (!providedSecret || !expectedSecret) return false;
  const providedDigest = createHash("sha256").update(providedSecret).digest();
  const expectedDigest = createHash("sha256").update(expectedSecret).digest();
  return timingSafeEqual(providedDigest, expectedDigest);
}

function parseOptionalDate(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const timestamp = Date.parse(trimmed);
  return Number.isFinite(timestamp) ? new Date(timestamp).toISOString() : null;
}

export function validateGmailWebhookPayload(
  raw: unknown
): { ok: true; data: GmailWebhookPayload } | { ok: false; error: string } {
  if (!raw || typeof raw !== "object") {
    return { ok: false, error: "Request body must be a JSON object." };
  }

  const record = raw as Record<string, unknown>;
  const messageId =
    typeof record.message_id === "string" ? record.message_id.trim() : "";
  if (!messageId) {
    return { ok: false, error: "Missing required field: message_id." };
  }
  if (messageId.length > MAX_MESSAGE_ID_LENGTH) {
    return { ok: false, error: "message_id exceeds maximum length." };
  }

  const from =
    typeof record.from === "string"
      ? record.from.trim().slice(0, MAX_HEADER_LENGTH)
      : "";
  const subject =
    typeof record.subject === "string"
      ? record.subject.trim().slice(0, MAX_HEADER_LENGTH)
      : "";
  const body =
    typeof record.body === "string"
      ? record.body.trim().slice(0, MAX_BODY_LENGTH)
      : "";

  if (!subject && !body) {
    return {
      ok: false,
      error: "Email payload must include at least subject or body.",
    };
  }

  return {
    ok: true,
    data: {
      message_id: messageId,
      from,
      subject,
      date: parseOptionalDate(record.date),
      body,
    },
  };
}

export async function processGmailWebhook(
  payload: GmailWebhookPayload,
  store: GmailWebhookStore
): Promise<GmailWebhookResponseBody> {
  // Claim message_id atomically first so concurrent retries cannot double-process.
  const claim = await store.claimEvent({
    message_id: payload.message_id,
    sender: payload.from || null,
    subject: payload.subject || null,
    email_date: payload.date,
  });

  if (!claim.claimed) {
    return {
      ok: true,
      matched: claim.existing.matched,
      status: claim.existing.detected_status,
      company: claim.existing.detected_company,
      message_id: payload.message_id,
      duplicate: true,
    };
  }

  let applicationMutated = false;

  try {
    const emailText = [payload.subject, payload.from, payload.body]
      .filter(Boolean)
      .join("\n");

    const trackedCandidates = await store.listTrackedCandidates();
    const trackedResult = parseEmailWithRegex(emailText, trackedCandidates);

    let status: ParsedEmailStatus | null = trackedResult.status;
    let company: string | null = trackedResult.matchedCompany;
    let matched = false;
    let action: Exclude<GmailWebhookAction, "processing"> = "ignored_no_status";
    let applicationId: string | null = null;
    let internshipId: string | null = null;

    if (status && trackedResult.matchedApplicationId) {
      const matchedCandidate = trackedCandidates.find(
        (c) => c.applicationId === trackedResult.matchedApplicationId
      );
      await store.updateApplicationStage(
        trackedResult.matchedApplicationId,
        status
      );
      applicationMutated = true;
      matched = true;
      action = "updated_application";
      applicationId = trackedResult.matchedApplicationId;
      internshipId = matchedCandidate?.internshipId ?? null;
    } else if (status) {
      // No tracked application matched; check the internships catalog.
      const catalogCandidates = await store.listInternshipCandidates();
      const catalogResult = parseEmailWithRegex(emailText, catalogCandidates);

      if (catalogResult.matchedApplicationId) {
        const matchedInternshipId = catalogResult.matchedApplicationId;
        const note = payload.subject
          ? `Auto-tracked from Gmail: ${payload.subject}`
          : "Auto-tracked from Gmail webhook.";
        const inserted = await store.insertApplication(
          matchedInternshipId,
          status,
          note
        );
        applicationMutated = true;
        matched = true;
        company = catalogResult.matchedCompany;
        status = catalogResult.status ?? status;
        action = "inserted_application";
        applicationId = inserted.id;
        internshipId = matchedInternshipId;
      } else {
        action = "pending_unmatched";
      }
    }

    await store.finalizeEvent({
      message_id: payload.message_id,
      detected_company: company,
      detected_status: status,
      matched,
      action,
      application_id: applicationId,
      internship_id: internshipId,
    });

    return {
      ok: true,
      matched,
      status,
      company,
      message_id: payload.message_id,
    };
  } catch (error) {
    // Release claim only if no application row was mutated so callers can safely retry.
    if (!applicationMutated) {
      try {
        await store.releaseClaim(payload.message_id);
      } catch {
        // Ignore cleanup failure and surface original error.
      }
    }
    throw error;
  }
}

interface ApplicationWithInternship {
  id: string;
  internship_id: string;
  internships:
    | { id: string; company: string; role: string }
    | { id: string; company: string; role: string }[]
    | null;
}

export function createSupabaseGmailWebhookStore(): GmailWebhookStore {
  const supabase = getSupabaseClient();

  return {
    async claimEvent(event) {
      const { error } = await supabase
        .from("gmail_webhook_events")
        .insert({
          message_id: event.message_id,
          sender: event.sender,
          subject: event.subject,
          email_date: event.email_date,
          action: "processing",
        });

      if (!error) {
        return { claimed: true };
      }

      if (error.code === "23505") {
        const { data: existing, error: fetchError } = await supabase
          .from("gmail_webhook_events")
          .select(
            "message_id, matched, detected_status, detected_company, action, application_id, internship_id"
          )
          .eq("message_id", event.message_id)
          .single();

        if (fetchError || !existing) {
          throw fetchError ?? new Error("Duplicate event could not be loaded.");
        }

        return {
          claimed: false,
          existing: existing as GmailWebhookEventRecord,
        };
      }

      throw error;
    },

    async releaseClaim(messageId) {
      await supabase
        .from("gmail_webhook_events")
        .delete()
        .eq("message_id", messageId)
        .eq("action", "processing");
    },

    async finalizeEvent(event) {
      const { error } = await supabase
        .from("gmail_webhook_events")
        .update({
          detected_company: event.detected_company,
          detected_status: event.detected_status,
          matched: event.matched,
          action: event.action,
          application_id: event.application_id,
          internship_id: event.internship_id,
          processed_at: new Date().toISOString(),
        })
        .eq("message_id", event.message_id);

      if (error) throw error;
    },

    async listTrackedCandidates() {
      const { data, error } = await supabase
        .from("applications")
        .select("id, internship_id, internships!inner(id, company, role)");

      if (error) throw error;

      const candidates: EmailCandidate[] = [];
      for (const row of (data ?? []) as unknown as ApplicationWithInternship[]) {
        const internship = Array.isArray(row.internships)
          ? row.internships[0]
          : row.internships;
        if (!internship) continue;
        candidates.push({
          applicationId: row.id,
          internshipId: row.internship_id,
          company: internship.company,
          role: internship.role,
        });
      }
      return candidates;
    },

    async listInternshipCandidates() {
      const candidates: EmailCandidate[] = [];
      for (let from = 0; ; from += INTERNSHIPS_BATCH_SIZE) {
        const { data, error } = await supabase
          .from("internships")
          .select("id, company, role")
          .order("created_at", { ascending: false })
          .range(from, from + INTERNSHIPS_BATCH_SIZE - 1);

        if (error) throw error;

        const batch = (data ?? []) as {
          id: string;
          company: string;
          role: string;
        }[];
        for (const item of batch) {
          candidates.push({
            applicationId: item.id,
            internshipId: item.id,
            company: item.company,
            role: item.role,
          });
        }
        if (batch.length < INTERNSHIPS_BATCH_SIZE) break;
      }
      return candidates;
    },

    async updateApplicationStage(applicationId, stage) {
      const { error } = await supabase
        .from("applications")
        .update({ stage, updated_at: new Date().toISOString() })
        .eq("id", applicationId);

      if (error) throw error;
    },

    async insertApplication(internshipId, stage, notes) {
      const now = new Date().toISOString();
      const { data, error } = await supabase
        .from("applications")
        .insert({
          internship_id: internshipId,
          stage,
          notes,
          created_at: now,
          updated_at: now,
        })
        .select("id")
        .single();

      if (error) throw error;
      return { id: (data as { id: string }).id };
    },
  };
}
