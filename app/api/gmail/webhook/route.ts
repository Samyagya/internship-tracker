import { NextResponse } from "next/server";
import {
  createSupabaseGmailWebhookStore,
  processGmailWebhook,
  validateGmailWebhookPayload,
  verifyWebhookSecret,
} from "@/lib/gmail-webhook";

export async function POST(request: Request) {
  const providedSecret = request.headers.get("x-webhook-secret");
  const expectedSecret = process.env.GMAIL_WEBHOOK_SECRET;

  if (!verifyWebhookSecret(providedSecret, expectedSecret)) {
    return NextResponse.json(
      { ok: false, error: "Unauthorized" },
      { status: 401 }
    );
  }

  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: "Invalid JSON request body." },
      { status: 400 }
    );
  }

  const validation = validateGmailWebhookPayload(rawBody);
  if (!validation.ok) {
    return NextResponse.json(
      { ok: false, error: validation.error },
      { status: 400 }
    );
  }

  try {
    const store = createSupabaseGmailWebhookStore();
    const result = await processGmailWebhook(validation.data, store);
    return NextResponse.json(result, { status: 200 });
  } catch (error) {
    const message =
      error instanceof Error ? error.message : "Failed to process webhook.";
    return NextResponse.json({ ok: false, error: message }, { status: 500 });
  }
}
