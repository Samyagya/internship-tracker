"use client";

import { useMemo, useState } from "react";
import { Loader2, Mail, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type {
  EmailCandidate,
  EmailParseResult,
  ParsedEmailStatus,
} from "@/lib/email-parser";
import type { Application, Internship } from "@/lib/types";

interface TrackedRow {
  application: Application;
  internship: Internship;
}

interface PasteEmailModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  trackedRows: TrackedRow[];
  onApplyStatus: (
    internshipId: string,
    status: ParsedEmailStatus,
    company: string
  ) => Promise<void>;
}

const STATUS_ITEMS: { value: ParsedEmailStatus; label: string }[] = [
  { value: "shortlisted", label: "Shortlisted" },
  { value: "rejected", label: "Rejected" },
];

const METHOD_LABELS: Record<EmailParseResult["method"], string> = {
  regex: "Regex match",
  ollama: "Ollama qwen3:4b",
  hybrid: "Regex + Ollama",
  none: "Needs manual review",
};

export function PasteEmailModal({
  open,
  onOpenChange,
  trackedRows,
  onApplyStatus,
}: PasteEmailModalProps) {
  const [emailText, setEmailText] = useState("");
  const [parsing, setParsing] = useState(false);
  const [applying, setApplying] = useState(false);
  const [parseResult, setParseResult] = useState<EmailParseResult | null>(null);
  const [selectedApplicationId, setSelectedApplicationId] = useState<string>("");
  const [selectedStatus, setSelectedStatus] = useState<ParsedEmailStatus | "">(
    ""
  );
  const [error, setError] = useState<string | null>(null);

  const candidates = useMemo<EmailCandidate[]>(
    () =>
      trackedRows.map(({ application, internship }) => ({
        applicationId: application.id,
        internshipId: internship.id,
        company: internship.company,
        role: internship.role,
      })),
    [trackedRows]
  );

  const applicationItems = useMemo(
    () =>
      trackedRows.map(({ application, internship }) => ({
        value: application.id,
        label: `${internship.company} — ${internship.role}`,
      })),
    [trackedRows]
  );

  const selectedRow = useMemo(
    () =>
      trackedRows.find((row) => row.application.id === selectedApplicationId) ??
      null,
    [trackedRows, selectedApplicationId]
  );

  function resetState() {
    setEmailText("");
    setParseResult(null);
    setSelectedApplicationId("");
    setSelectedStatus("");
    setError(null);
    setParsing(false);
    setApplying(false);
  }

  function handleOpenChange(nextOpen: boolean) {
    if (!nextOpen) {
      resetState();
    }
    onOpenChange(nextOpen);
  }

  async function handleParse() {
    const trimmed = emailText.trim();
    if (!trimmed) {
      setError("Paste an email subject or body snippet first.");
      return;
    }

    setError(null);
    setParsing(true);
    try {
      const response = await fetch("/api/parse-email", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ emailText: trimmed, candidates }),
      });

      const payload = (await response.json()) as EmailParseResult & {
        error?: string;
      };
      if (!response.ok) {
        throw new Error(payload.error || "Failed to parse email snippet.");
      }

      setParseResult(payload);
      setSelectedApplicationId(payload.matchedApplicationId ?? "");
      setSelectedStatus(payload.status ?? "");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to parse email snippet."
      );
    } finally {
      setParsing(false);
    }
  }

  async function handleApply() {
    if (!selectedRow || !selectedStatus) return;

    setError(null);
    setApplying(true);
    try {
      await onApplyStatus(
        selectedRow.internship.id,
        selectedStatus,
        selectedRow.internship.company
      );
      handleOpenChange(false);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not update application status."
      );
    } finally {
      setApplying(false);
    }
  }

  const canApply = Boolean(selectedRow && selectedStatus && !applying);

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Mail className="size-4 text-muted-foreground" />
            Paste Email Text
          </DialogTitle>
          <DialogDescription>
            Paste an email snippet from a recruiter or ATS. Uses regex first,
            with an optional local Ollama{" "}
            <code className="rounded bg-muted px-1 py-0.5 font-mono text-[11px]">
              qwen3:4b
            </code>{" "}
            fallback when ambiguous.
          </DialogDescription>
        </DialogHeader>

        {trackedRows.length === 0 ? (
          <div className="rounded-lg border border-dashed bg-muted/30 px-4 py-6 text-center text-xs text-muted-foreground">
            Track at least one internship in{" "}
            <span className="font-medium text-foreground">Open Now</span> before
            matching email updates.
          </div>
        ) : (
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="email-snippet"
                className="text-xs font-medium text-foreground"
              >
                Email snippet
              </label>
              <Textarea
                id="email-snippet"
                value={emailText}
                onChange={(e) => setEmailText(e.target.value)}
                placeholder={
                  "Hi, thank you for applying to Acme Corp. We would love to invite you to the next round..."
                }
                className="min-h-32 resize-y text-sm"
              />
            </div>

            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] text-muted-foreground">
                Matching against {trackedRows.length} tracked{" "}
                {trackedRows.length === 1 ? "application" : "applications"}
              </span>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={handleParse}
                disabled={parsing || !emailText.trim()}
              >
                {parsing ? (
                  <>
                    <Loader2 className="size-3.5 animate-spin" />
                    Parsing...
                  </>
                ) : (
                  <>
                    <Sparkles className="size-3.5" />
                    Parse Email
                  </>
                )}
              </Button>
            </div>

            {parseResult && (
              <div className="space-y-3 rounded-lg border bg-muted/25 p-3.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant="outline" className="text-[11px] font-medium">
                    {METHOD_LABELS[parseResult.method]}
                  </Badge>
                  {parseResult.ollamaAvailable === false && (
                    <span className="text-[11px] text-muted-foreground">
                      Ollama not running — regex only
                    </span>
                  )}
                </div>

                <p className="text-xs leading-relaxed text-muted-foreground">
                  {parseResult.reason}
                </p>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1">
                    <label
                      htmlFor="matched-application"
                      className="text-xs font-medium text-foreground"
                    >
                      Application
                    </label>
                    <Select
                      items={applicationItems}
                      value={selectedApplicationId}
                      onValueChange={(value) =>
                        setSelectedApplicationId(value ?? "")
                      }
                    >
                      <SelectTrigger
                        id="matched-application"
                        className="h-8 w-full bg-card text-xs"
                      >
                        <SelectValue placeholder="Select application" />
                      </SelectTrigger>
                      <SelectContent>
                        {applicationItems.map((item) => (
                          <SelectItem key={item.value} value={item.value}>
                            {item.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  <div className="space-y-1">
                    <label
                      htmlFor="parsed-status"
                      className="text-xs font-medium text-foreground"
                    >
                      New status
                    </label>
                    <Select
                      items={STATUS_ITEMS}
                      value={selectedStatus}
                      onValueChange={(value) =>
                        setSelectedStatus(
                          (value as ParsedEmailStatus | null) ?? ""
                        )
                      }
                    >
                      <SelectTrigger
                        id="parsed-status"
                        className="h-8 w-full bg-card text-xs"
                      >
                        <SelectValue placeholder="Select status" />
                      </SelectTrigger>
                      <SelectContent>
                        {STATUS_ITEMS.map((item) => (
                          <SelectItem key={item.value} value={item.value}>
                            {item.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </div>
            )}

            {error && (
              <p
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
              >
                {error}
              </p>
            )}
          </div>
        )}

        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => handleOpenChange(false)}
          >
            Cancel
          </Button>
          {trackedRows.length > 0 && (
            <Button
              type="button"
              size="sm"
              disabled={!canApply}
              onClick={handleApply}
            >
              {applying ? (
                <>
                  <Loader2 className="size-3.5 animate-spin" />
                  Updating...
                </>
              ) : (
                "Update Status"
              )}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
