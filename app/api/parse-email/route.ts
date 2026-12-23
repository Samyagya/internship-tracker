import { NextResponse } from "next/server";
import {
  parseEmailWithRegex,
  type EmailCandidate,
  type EmailParseResult,
  type ParsedEmailStatus,
} from "@/lib/email-parser";

interface ParseEmailRequest {
  emailText?: unknown;
  candidates?: unknown;
}

interface OllamaParsedPayload {
  status?: unknown;
  application_id?: unknown;
  company?: unknown;
  reason?: unknown;
}

const DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434";
const DEFAULT_OLLAMA_MODEL = "qwen3:4b";
const OLLAMA_TIMEOUT_MS = 30_000;

function sanitizeCandidates(raw: unknown): EmailCandidate[] {
  if (!Array.isArray(raw)) return [];
  const list: EmailCandidate[] = [];
  for (const item of raw) {
    if (!item || typeof item !== "object") continue;
    const record = item as Record<string, unknown>;
    if (
      typeof record.applicationId === "string" &&
      typeof record.internshipId === "string" &&
      typeof record.company === "string" &&
      typeof record.role === "string"
    ) {
      list.push({
        applicationId: record.applicationId,
        internshipId: record.internshipId,
        company: record.company,
        role: record.role,
      });
    }
  }
  return list;
}

function stripThinkBlocks(text: string): string {
  return text.replace(/<think>[\s\S]*?<\/think>/gi, "").trim();
}

function extractJsonObject(raw: string): OllamaParsedPayload | null {
  const cleaned = stripThinkBlocks(raw);
  try {
    return JSON.parse(cleaned) as OllamaParsedPayload;
  } catch {
    const start = cleaned.indexOf("{");
    const end = cleaned.lastIndexOf("}");
    if (start === -1 || end === -1 || end <= start) return null;
    try {
      return JSON.parse(cleaned.slice(start, end + 1)) as OllamaParsedPayload;
    } catch {
      return null;
    }
  }
}

async function parseWithOllama(
  emailText: string,
  candidates: EmailCandidate[]
): Promise<{
  available: boolean;
  status: ParsedEmailStatus | null;
  matchedApplicationId: string | null;
  matchedCompany: string | null;
  reason: string | null;
}> {
  const baseUrl = (process.env.OLLAMA_URL || DEFAULT_OLLAMA_URL).replace(
    /\/+$/,
    ""
  );
  const model = process.env.OLLAMA_MODEL || DEFAULT_OLLAMA_MODEL;

  const candidateList = candidates.map((c) => ({
    application_id: c.applicationId,
    company: c.company,
    role: c.role,
  }));

  const systemPrompt = [
    "You classify internship application update emails.",
    "Respond ONLY with a valid JSON object matching this exact schema:",
    '{"status": "shortlisted" | "rejected" | null, "application_id": string | null, "company": string | null, "reason": string}',
    "Rules:",
    '- Set status to "shortlisted" for interviews, assessments, OAs, next rounds, or moving forward.',
    '- Set status to "rejected" for rejections, declines, not moving forward, or filled positions.',
    "- Set status to null if it is just an acknowledgment or unclear.",
    "- Set application_id strictly to one of the provided candidate application_id values, or null if none match.",
  ].join("\n");

  const userPrompt = [
    "Tracked applications:",
    JSON.stringify(candidateList, null, 2),
    "",
    "Email snippet:",
    emailText.slice(0, 4000),
  ].join("\n");

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), OLLAMA_TIMEOUT_MS);

  try {
    const response = await fetch(`${baseUrl}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({
        model,
        stream: false,
        format: "json",
        think: false,
        options: { temperature: 0 },
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: userPrompt },
        ],
      }),
    });

    if (!response.ok) {
      return {
        available: false,
        status: null,
        matchedApplicationId: null,
        matchedCompany: null,
        reason: null,
      };
    }

    const data = (await response.json()) as {
      message?: { content?: string };
      response?: string;
    };
    const content = data.message?.content ?? data.response ?? "";
    const parsed = extractJsonObject(content);
    if (!parsed) {
      return {
        available: true,
        status: null,
        matchedApplicationId: null,
        matchedCompany: null,
        reason: "Ollama returned an unreadable response.",
      };
    }

    const validStatus: ParsedEmailStatus | null =
      parsed.status === "shortlisted" || parsed.status === "rejected"
        ? parsed.status
        : null;

    let matchedCandidate: EmailCandidate | null = null;
    if (typeof parsed.application_id === "string") {
      matchedCandidate =
        candidates.find((c) => c.applicationId === parsed.application_id) ??
        null;
    }
    if (!matchedCandidate && typeof parsed.company === "string") {
      const needle = parsed.company.trim().toLowerCase();
      if (needle) {
        matchedCandidate =
          candidates.find(
            (c) => c.company.trim().toLowerCase() === needle
          ) ?? null;
      }
    }

    return {
      available: true,
      status: validStatus,
      matchedApplicationId: matchedCandidate?.applicationId ?? null,
      matchedCompany: matchedCandidate?.company ?? null,
      reason:
        typeof parsed.reason === "string" && parsed.reason.trim()
          ? parsed.reason.trim()
          : null,
    };
  } catch {
    return {
      available: false,
      status: null,
      matchedApplicationId: null,
      matchedCompany: null,
      reason: null,
    };
  } finally {
    clearTimeout(timer);
  }
}

export async function POST(request: Request) {
  let body: ParseEmailRequest;
  try {
    body = (await request.json()) as ParseEmailRequest;
  } catch {
    return NextResponse.json(
      { error: "Invalid JSON request body." },
      { status: 400 }
    );
  }

  const emailText =
    typeof body.emailText === "string" ? body.emailText.trim() : "";
  if (!emailText) {
    return NextResponse.json(
      { error: "Please paste an email snippet first." },
      { status: 400 }
    );
  }

  const candidates = sanitizeCandidates(body.candidates);
  const regexResult = parseEmailWithRegex(emailText, candidates);

  // If regex already matched both status and application, return immediately.
  if (regexResult.status && regexResult.matchedApplicationId) {
    return NextResponse.json(regexResult);
  }

  // Optional local Ollama qwen3:4b fallback when regex is incomplete.
  const ollama = await parseWithOllama(emailText, candidates);
  if (!ollama.available) {
    const fallbackResult: EmailParseResult = {
      ...regexResult,
      ollamaUsed: false,
      ollamaAvailable: false,
    };
    return NextResponse.json(fallbackResult);
  }

  const status = regexResult.status ?? ollama.status;
  const matchedApplicationId =
    regexResult.matchedApplicationId ?? ollama.matchedApplicationId;
  const matchedCompany = regexResult.matchedCompany ?? ollama.matchedCompany;

  const usedRegex = Boolean(
    regexResult.status || regexResult.matchedApplicationId
  );
  const usedOllama = Boolean(
    (!regexResult.status && ollama.status) ||
      (!regexResult.matchedApplicationId && ollama.matchedApplicationId)
  );

  const method: EmailParseResult["method"] =
    usedRegex && usedOllama
      ? "hybrid"
      : usedOllama
        ? "ollama"
        : usedRegex
          ? "regex"
          : "none";

  const confidence: EmailParseResult["confidence"] =
    status && matchedApplicationId
      ? usedOllama
        ? "medium"
        : "high"
      : status || matchedApplicationId
        ? "medium"
        : "low";

  const reason = usedOllama
    ? ollama.reason ||
      `Ollama (${process.env.OLLAMA_MODEL || DEFAULT_OLLAMA_MODEL}) assisted with missing fields.`
    : regexResult.reason;

  const merged: EmailParseResult = {
    status,
    matchedApplicationId,
    matchedCompany,
    method,
    confidence,
    reason,
    ollamaUsed: usedOllama,
    ollamaAvailable: true,
  };

  return NextResponse.json(merged);
}
