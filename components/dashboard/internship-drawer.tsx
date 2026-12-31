"use client";

import { useState } from "react";
import {
  CalendarClock,
  Check,
  ExternalLink,
  GitBranch,
  MapPin,
  Tag,
  Trash2,
  Wallet,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import {
  APPLICATION_STAGES,
  VERIFICATION_META,
  formatShortDate,
  getCompanyHostname,
  getSourceRepoUrl,
} from "@/lib/constants";
import type { Application, ApplicationStage, Internship } from "@/lib/types";
import { VerificationBadge } from "./status-badges";

const STAGE_ITEMS = [
  { value: "none", label: "Not tracked" },
  ...APPLICATION_STAGES.map((s) => ({ value: s.value, label: s.label })),
];

interface InternshipDrawerProps {
  internship: Internship | null;
  application: Application | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUpsertApplication: (
    internshipId: string,
    stage: ApplicationStage,
    notes: string | null
  ) => Promise<void>;
  onRemoveApplication: (applicationId: string) => Promise<void>;
  onDismissInternship: (internship: Internship) => Promise<void>;
}

export function InternshipDrawer({
  internship,
  application,
  open,
  onOpenChange,
  onUpsertApplication,
  onRemoveApplication,
  onDismissInternship,
}: InternshipDrawerProps) {
  const bodyKey = `${internship?.id ?? "none"}-${application?.id ?? "none"}`;

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="w-full overflow-y-auto p-0 sm:max-w-lg"
      >
        {internship && (
          <InternshipDrawerBody
            key={bodyKey}
            internship={internship}
            application={application}
            onUpsertApplication={onUpsertApplication}
            onRemoveApplication={onRemoveApplication}
            onDismissInternship={onDismissInternship}
          />
        )}
      </SheetContent>
    </Sheet>
  );
}

function InternshipDrawerBody({
  internship,
  application,
  onUpsertApplication,
  onRemoveApplication,
  onDismissInternship,
}: {
  internship: Internship;
  application: Application | null;
  onUpsertApplication: InternshipDrawerProps["onUpsertApplication"];
  onRemoveApplication: InternshipDrawerProps["onRemoveApplication"];
  onDismissInternship: InternshipDrawerProps["onDismissInternship"];
}) {
  const [notes, setNotes] = useState(application?.notes ?? "");
  const [savingStage, setSavingStage] = useState(false);
  const [savingNotes, setSavingNotes] = useState(false);
  const [notesSaved, setNotesSaved] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [dismissing, setDismissing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const currentStageValue = application?.stage ?? "none";

  async function handleStageChange(value: string | null) {
    if (!internship || !value) return;
    setActionError(null);

    if (value === "none") {
      if (!application) return;
      setRemoving(true);
      try {
        await onRemoveApplication(application.id);
      } catch (err) {
        setActionError(
          err instanceof Error ? err.message : "Could not remove application."
        );
      } finally {
        setRemoving(false);
      }
      return;
    }

    setSavingStage(true);
    try {
      await onUpsertApplication(
        internship.id,
        value as ApplicationStage,
        notes.trim() || null
      );
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not update tracker stage."
      );
    } finally {
      setSavingStage(false);
    }
  }

  async function handleSaveNotes() {
    if (!internship) return;
    setActionError(null);
    setSavingNotes(true);
    setNotesSaved(false);
    try {
      await onUpsertApplication(
        internship.id,
        application?.stage ?? "saved",
        notes.trim() || null
      );
      setNotesSaved(true);
      window.setTimeout(() => setNotesSaved(false), 2000);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not save notes."
      );
    } finally {
      setSavingNotes(false);
    }
  }

  async function handleRemove() {
    if (!application) return;
    setActionError(null);
    setRemoving(true);
    try {
      await onRemoveApplication(application.id);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not remove from tracker."
      );
    } finally {
      setRemoving(false);
    }
  }

  async function handleDismiss() {
    setActionError(null);
    setDismissing(true);
    try {
      await onDismissInternship(internship);
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not dismiss internship."
      );
      setDismissing(false);
    }
  }

  return (
    <>
            <SheetHeader className="gap-2.5 border-b px-6 py-5 pr-12">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-medium text-muted-foreground">
                  {internship.company}
                </span>
                <VerificationBadge
                  status={internship.verification_status}
                  withTooltip={false}
                />
                {internship.status === "closed" && (
                  <Badge variant="outline" className="rounded-full text-[11px]">
                    Closed
                  </Badge>
                )}
              </div>
              <SheetTitle className="text-lg leading-snug font-semibold tracking-tight">
                {internship.role}
              </SheetTitle>
              <SheetDescription className="text-xs leading-relaxed">
                {VERIFICATION_META[internship.verification_status].description}
              </SheetDescription>
            </SheetHeader>

            <div className="flex flex-col gap-6 px-6 py-5">
              {/* Key details */}
              <dl className="grid grid-cols-2 gap-x-4 gap-y-4 text-sm">
                <div className="space-y-1">
                  <dt className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <MapPin className="size-3.5" />
                    Location
                  </dt>
                  <dd className="font-medium text-foreground">
                    {internship.location || "Unspecified"}
                  </dd>
                </div>

                <div className="space-y-1">
                  <dt className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <Tag className="size-3.5" />
                    Domain
                  </dt>
                  <dd className="font-medium text-foreground">
                    {internship.domain ?? "Unspecified"}
                  </dd>
                </div>

                <div className="space-y-1">
                  <dt className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <Wallet className="size-3.5" />
                    Stipend
                  </dt>
                  <dd className="font-medium text-foreground tabular-nums">
                    {internship.stipend ?? "Not listed"}
                  </dd>
                </div>

                <div className="space-y-1">
                  <dt className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <CalendarClock className="size-3.5" />
                    Deadline
                  </dt>
                  <dd className="font-medium text-foreground tabular-nums">
                    Not listed
                  </dd>
                </div>
              </dl>

              <Separator />

              {/* Job Description */}
              <section className="space-y-2">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Job Description
                </h3>
                <p className="text-sm leading-relaxed text-foreground/90 whitespace-pre-wrap">
                  {internship.jd_summary?.trim() ||
                    "No summary captured yet for this listing. Open the application link to read the full description."}
                </p>
              </section>

              <Separator />

              {/* Links */}
              <section className="space-y-2.5">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Links
                </h3>
                <div className="grid gap-2">
                  <a
                    href={internship.apply_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between gap-3 rounded-md border bg-muted/40 px-3 py-2.5 text-sm transition-colors hover:bg-muted"
                  >
                    <div className="min-w-0">
                      <div className="font-medium text-foreground">
                        Company / Application Link
                      </div>
                      <div className="truncate text-xs text-muted-foreground">
                        {getCompanyHostname(internship.apply_url)}
                      </div>
                    </div>
                    <ExternalLink className="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground" />
                  </a>

                  <a
                    href={getSourceRepoUrl(internship.source_repo)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between gap-3 rounded-md border bg-muted/40 px-3 py-2.5 text-sm transition-colors hover:bg-muted"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-medium text-foreground">
                        <GitBranch className="size-3.5 text-muted-foreground" />
                        Source Listing
                      </div>
                      <div className="truncate font-mono text-xs text-muted-foreground">
                        {internship.source_repo}
                      </div>
                    </div>
                    <ExternalLink className="size-4 shrink-0 text-muted-foreground transition-colors group-hover:text-foreground" />
                  </a>
                </div>
                <p className="text-xs text-muted-foreground tabular-nums">
                  {internship.posted_at
                    ? `Posted ${formatShortDate(internship.posted_at)} · Added ${formatShortDate(internship.created_at)}`
                    : `Added ${formatShortDate(internship.created_at)}`}
                </p>
              </section>

              <Separator />

              {/* Personal Tracker Controls */}
              <section className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                    My Tracker
                  </h3>
                  {application && (
                    <span className="text-xs text-muted-foreground tabular-nums">
                      Updated {formatShortDate(application.updated_at)}
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="drawer-stage"
                    className="text-xs font-medium text-foreground"
                  >
                    Application stage
                  </label>
                  <Select
                    items={STAGE_ITEMS}
                    value={currentStageValue}
                    onValueChange={handleStageChange}
                    disabled={savingStage || removing}
                  >
                    <SelectTrigger id="drawer-stage" className="w-full">
                      <SelectValue placeholder="Not tracked" />
                    </SelectTrigger>
                    <SelectContent>
                      {STAGE_ITEMS.map((item) => (
                        <SelectItem key={item.value} value={item.value}>
                          {item.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="drawer-notes"
                    className="text-xs font-medium text-foreground"
                  >
                    Notes
                  </label>
                  <Textarea
                    id="drawer-notes"
                    value={notes}
                    onChange={(e) => {
                      setNotes(e.target.value);
                      if (notesSaved) setNotesSaved(false);
                    }}
                    placeholder="Referral contact, resume version, OA deadline, interview prep notes..."
                    className="min-h-24 resize-y text-sm"
                  />
                  <div className="flex items-center justify-between gap-2 pt-1">
                    {application ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={handleRemove}
                        disabled={removing || dismissing}
                        className="text-muted-foreground hover:text-foreground"
                      >
                        {removing ? "Removing..." : "Remove from tracker"}
                      </Button>
                    ) : (
                      <span className="text-xs text-muted-foreground">
                        Saving notes adds this role to your tracker.
                      </span>
                    )}

                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={handleSaveNotes}
                      disabled={savingNotes}
                    >
                      {notesSaved ? (
                        <>
                          <Check className="size-3.5 text-emerald-600" />
                          Saved
                        </>
                      ) : savingNotes ? (
                        "Saving..."
                      ) : (
                        "Save Notes"
                      )}
                    </Button>
                  </div>
                </div>

                {actionError && (
                  <p className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive">
                    {actionError}
                  </p>
                )}
              </section>
            </div>

            <SheetFooter className="border-t bg-muted/30 px-6 py-4">
              <div className="flex w-full flex-col gap-2">
                <div className="flex w-full items-center gap-2">
                  <a
                    href={internship.apply_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-9 flex-1 items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  >
                    Apply Externally
                    <ExternalLink className="size-3.5" />
                  </a>
                  {!application && (
                    <Button
                      type="button"
                      variant="outline"
                      className="h-9"
                      disabled={savingStage || dismissing}
                      onClick={() => handleStageChange("saved")}
                    >
                      {savingStage ? "Saving..." : "Save Role"}
                    </Button>
                  )}
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleDismiss}
                  disabled={dismissing || removing || savingStage || savingNotes}
                  title="Hide from dashboard and block future 12-hour scans"
                  className="w-full text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                >
                  <Trash2 className="size-3.5" />
                  {dismissing ? "Dismissing..." : "Dismiss permanently"}
                </Button>
              </div>
            </SheetFooter>
    </>
  );
}
