"use client";

import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Bookmark,
  CalendarClock,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Mail,
  MoreHorizontal,
  RefreshCw,
  Rocket,
  Search,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  APPLICATION_STAGES,
  formatFullDateTime,
  formatRelativeTime,
  formatShortDate,
  formatTrackedDate,
  formatTrackedDateCompact,
  getCityBuckets,
  getCompanyHostname,
  getMonthSortOrder,
  getStipendCategory,
} from "@/lib/constants";
import { getSupabaseClient } from "@/lib/supabase";
import type {
  Application,
  ApplicationStage,
  HistoricalCycle,
  Internship,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { DomainFilter } from "./domain-filter";
import { MultiSelectFilter } from "./multi-select-filter";
import { InternshipDrawer } from "./internship-drawer";
import { PasteEmailModal } from "./paste-email-modal";
import { StageBadge, VerificationBadge } from "./status-badges";
import type { ParsedEmailStatus } from "@/lib/email-parser";

type TabValue = "open" | "upcoming" | "tracker";
type VerificationFilter = "all" | "verified" | "not_verified";
type StipendFilter = "all" | "paid" | "unpaid";
type StageFilter = "all" | ApplicationStage;
type AddedSortOrder = "newest" | "oldest";

const VERIFICATION_ITEMS = [
  { value: "all", label: "All statuses" },
  { value: "verified", label: "Verified" },
  { value: "not_verified", label: "Not Verified" },
];

const STIPEND_ITEMS = [
  { value: "all", label: "All compensation" },
  { value: "paid", label: "Paid" },
  { value: "unpaid", label: "Unpaid" },
];

const OPEN_PAGE_SIZE = 50;

function getEffectivePostedMs(item: Internship): number {
  const postedMs = item.posted_at ? Date.parse(item.posted_at) : Number.NaN;
  if (!Number.isNaN(postedMs)) return postedMs;
  const createdMs = Date.parse(item.created_at);
  return Number.isNaN(createdMs) ? 0 : createdMs;
}

function compareInternshipsNewestFirst(a: Internship, b: Internship): number {
  const effectiveDiff = getEffectivePostedMs(b) - getEffectivePostedMs(a);
  if (effectiveDiff !== 0) return effectiveDiff;
  const createdDiff =
    (Date.parse(b.created_at) || 0) - (Date.parse(a.created_at) || 0);
  if (createdDiff !== 0) return createdDiff;
  return b.id.localeCompare(a.id);
}

function getPaginationItems(
  currentPage: number,
  totalPages: number
): (number | "ellipsis")[] {
  if (totalPages <= 7) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  let left = Math.max(2, currentPage - 1);
  let right = Math.min(totalPages - 1, currentPage + 1);

  if (currentPage <= 3) {
    left = 2;
    right = Math.min(totalPages - 1, 4);
  } else if (currentPage >= totalPages - 2) {
    left = Math.max(2, totalPages - 3);
    right = totalPages - 1;
  }

  const items: (number | "ellipsis")[] = [1];
  if (left > 3) {
    items.push("ellipsis");
  } else if (left === 3) {
    items.push(2);
  }
  for (let page = left; page <= right; page += 1) {
    items.push(page);
  }
  if (right < totalPages - 2) {
    items.push("ellipsis");
  } else if (right === totalPages - 2) {
    items.push(totalPages - 1);
  }
  items.push(totalPages);
  return items;
}

const INLINE_STAGE_ITEMS = APPLICATION_STAGES.map((stage) => ({
  value: stage.value,
  label: stage.label,
}));

export function DashboardClient() {
  const [activeTab, setActiveTab] = useState<TabValue>("open");
  const [internships, setInternships] = useState<Internship[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [cycles, setCycles] = useState<HistoricalCycle[]>([]);
  const [dismissedUrls, setDismissedUrls] = useState<Set<string>>(
    () => new Set()
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters (defaulting to All per PRD)
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCities, setSelectedCities] = useState<string[]>([]);
  const [selectedDomains, setSelectedDomains] = useState<string[]>([]);
  const [verificationFilter, setVerificationFilter] =
    useState<VerificationFilter>("all");
  const [stipendFilter, setStipendFilter] = useState<StipendFilter>("all");
  const [startupsOnly, setStartupsOnly] = useState(false);
  const [stageFilter, setStageFilter] = useState<StageFilter>("all");
  const [addedSortOrder, setAddedSortOrder] =
    useState<AddedSortOrder>("newest");
  const [currentPage, setCurrentPage] = useState(1);
  const openTableRef = useRef<HTMLDivElement>(null);

  // Detail drawer
  const [selectedInternshipId, setSelectedInternshipId] = useState<
    string | null
  >(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Paste Email Text modal
  const [emailModalOpen, setEmailModalOpen] = useState(false);

  // Busy row IDs for quick save/stage/dismiss updates
  const [busyIds, setBusyIds] = useState<Record<string, boolean>>({});
  const [inlineNotice, setInlineNotice] = useState<string | null>(null);
  const [undoToast, setUndoToast] = useState<{
    applyUrl: string;
    company: string;
    role: string;
    removedApplications: Application[];
  } | null>(null);
  const undoTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (undoTimerRef.current !== null) {
        window.clearTimeout(undoTimerRef.current);
      }
    };
  }, []);

  const fetchAll = useCallback(async () => {
    const supabase = getSupabaseClient();
    const BATCH_SIZE = 1000;

    const fetchAllInternships = async () => {
      const rows: Internship[] = [];
      for (let from = 0; ; from += BATCH_SIZE) {
        const { data, error: batchError } = await supabase
          .from("internships")
          .select("*")
          .order("effective_posted_at", { ascending: false })
          .order("created_at", { ascending: false })
          .order("id", { ascending: false })
          .range(from, from + BATCH_SIZE - 1);

        if (batchError) throw batchError;

        const batch = (data ?? []) as Internship[];
        rows.push(...batch);
        if (batch.length < BATCH_SIZE) break;
      }
      return rows;
    };

    const fetchAllDismissedUrls = async () => {
      const urls = new Set<string>();
      for (let from = 0; ; from += BATCH_SIZE) {
        const { data, error: batchError } = await supabase
          .from("dismissed_internships")
          .select("apply_url")
          .order("apply_url", { ascending: true })
          .range(from, from + BATCH_SIZE - 1);

        if (batchError) throw batchError;

        const batch = (data ?? []) as { apply_url: string }[];
        for (const row of batch) {
          if (typeof row.apply_url === "string" && row.apply_url.trim()) {
            urls.add(row.apply_url.trim());
          }
        }
        if (batch.length < BATCH_SIZE) break;
      }
      return urls;
    };

    const [internshipsData, applicationsRes, cyclesRes, dismissedData] =
      await Promise.all([
        fetchAllInternships(),
        supabase
          .from("applications")
          .select("*")
          .order("created_at", { ascending: false }),
        supabase
          .from("historical_cycles")
          .select("*")
          .order("company", { ascending: true }),
        fetchAllDismissedUrls(),
      ]);

    if (applicationsRes.error) throw applicationsRes.error;
    if (cyclesRes.error) throw cyclesRes.error;

    return {
      internships: internshipsData,
      applications: (applicationsRes.data ?? []) as Application[],
      cycles: (cyclesRes.data ?? []) as HistoricalCycle[],
      dismissedUrls: dismissedData,
    };
  }, []);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAll();
      setInternships(data.internships);
      setApplications(data.applications);
      setCycles(data.cycles);
      setDismissedUrls(data.dismissedUrls);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to load internships from Supabase."
      );
    } finally {
      setLoading(false);
    }
  }, [fetchAll]);

  useEffect(() => {
    let cancelled = false;
    fetchAll()
      .then((data) => {
        if (cancelled) return;
        setInternships(data.internships);
        setApplications(data.applications);
        setCycles(data.cycles);
        setDismissedUrls(data.dismissedUrls);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load internships from Supabase."
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [fetchAll]);

  const applicationsByInternshipId = useMemo(() => {
    const map = new Map<string, Application>();
    for (const app of applications) {
      map.set(app.internship_id, app);
    }
    return map;
  }, [applications]);

  const internshipsById = useMemo(() => {
    const map = new Map<string, Internship>();
    for (const item of internships) {
      map.set(item.id, item);
    }
    return map;
  }, [internships]);

  const lastUpdatedAt = useMemo(() => {
    let latestMs = -Infinity;
    let latestIso: string | null = null;
    for (const item of internships) {
      const ms = Date.parse(item.created_at);
      if (!Number.isNaN(ms) && ms > latestMs) {
        latestMs = ms;
        latestIso = item.created_at;
      }
    }
    return latestIso;
  }, [internships]);

  // Dynamic filter options discovered from loaded data
  const openInternships = useMemo(
    () =>
      internships
        .filter(
          (item) =>
            item.status === "open" && !dismissedUrls.has(item.apply_url.trim())
        )
        .sort(compareInternshipsNewestFirst),
    [internships, dismissedUrls]
  );

  const startupOpenCount = useMemo(
    () => openInternships.filter((item) => item.source_type === "startup").length,
    [openInternships]
  );

  const cityOptions = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of openInternships) {
      const buckets = getCityBuckets(item.location);
      for (const city of buckets) {
        counts.set(city, (counts.get(city) ?? 0) + 1);
      }
    }
    for (const city of selectedCities) {
      if (!counts.has(city)) counts.set(city, 0);
    }
    return Array.from(counts.entries())
      .sort((a, b) => {
        if (b[1] !== a[1]) return b[1] - a[1];
        return a[0].localeCompare(b[0]);
      })
      .map(([city, count]) => ({ value: city, label: city, count }));
  }, [openInternships, selectedCities]);

  const domainOptions = useMemo(() => {
    const counts = new Map<string, number>();
    for (const item of openInternships) {
      const domain = item.domain?.trim() || "Other";
      counts.set(domain, (counts.get(domain) ?? 0) + 1);
    }
    for (const domain of selectedDomains) {
      if (!counts.has(domain)) counts.set(domain, 0);
    }
    return Array.from(counts.entries())
      .sort((a, b) => {
        if (b[1] !== a[1]) return b[1] - a[1];
        return a[0].localeCompare(b[0]);
      })
      .map(([domain, count]) => ({ value: domain, label: domain, count }));
  }, [openInternships, selectedDomains]);

  const deferredSearchQuery = useDeferredValue(searchQuery);

  const filteredOpenInternships = useMemo(() => {
    const q = deferredSearchQuery.trim().toLowerCase();
    const selectedCityKeys = new Set(
      selectedCities.map((c) => c.trim().toLowerCase())
    );
    const selectedDomainKeys = new Set(
      selectedDomains.map((d) => d.trim().toLowerCase())
    );
    return openInternships.filter((item) => {
      if (startupsOnly && item.source_type !== "startup") {
        return false;
      }
      if (selectedCityKeys.size > 0) {
        const buckets = getCityBuckets(item.location);
        if (!buckets.some((city) => selectedCityKeys.has(city.toLowerCase()))) {
          return false;
        }
      }
      if (selectedDomainKeys.size > 0) {
        const itemDomain = (item.domain?.trim() || "Other").toLowerCase();
        if (!selectedDomainKeys.has(itemDomain)) {
          return false;
        }
      }
      if (
        verificationFilter !== "all" &&
        item.verification_status !== verificationFilter
      ) {
        return false;
      }
      if (stipendFilter !== "all") {
        const category = getStipendCategory(item.stipend);
        if (category !== stipendFilter && category !== "not_revealed") {
          return false;
        }
      }
      if (q) {
        const haystack = [
          item.company,
          item.role,
          item.domain ?? "",
          item.location,
          item.source_repo,
        ]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [
    openInternships,
    startupsOnly,
    selectedCities,
    selectedDomains,
    verificationFilter,
    stipendFilter,
    deferredSearchQuery,
  ]);

  const hasActiveFilters =
    searchQuery.trim() !== "" ||
    startupsOnly ||
    selectedCities.length > 0 ||
    selectedDomains.length > 0 ||
    verificationFilter !== "all" ||
    stipendFilter !== "all";

  const totalOpenPages = Math.max(
    1,
    Math.ceil(filteredOpenInternships.length / OPEN_PAGE_SIZE)
  );
  const safeCurrentPage = Math.min(currentPage, totalOpenPages);
  const pageStartIndex = (safeCurrentPage - 1) * OPEN_PAGE_SIZE;
  const paginatedOpenInternships = useMemo(
    () =>
      filteredOpenInternships.slice(
        pageStartIndex,
        pageStartIndex + OPEN_PAGE_SIZE
      ),
    [filteredOpenInternships, pageStartIndex]
  );
  const pageRangeStart =
    filteredOpenInternships.length === 0 ? 0 : pageStartIndex + 1;
  const pageRangeEnd = Math.min(
    pageStartIndex + OPEN_PAGE_SIZE,
    filteredOpenInternships.length
  );
  const paginationItems = useMemo(
    () => getPaginationItems(safeCurrentPage, totalOpenPages),
    [safeCurrentPage, totalOpenPages]
  );

  function goToPage(page: number) {
    const nextPage = Math.min(Math.max(1, page), totalOpenPages);
    setCurrentPage(nextPage);
    if (openTableRef.current) {
      const rect = openTableRef.current.getBoundingClientRect();
      if (rect.top < 0) {
        openTableRef.current.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }
    }
  }

  function clearFilters() {
    setSearchQuery("");
    setStartupsOnly(false);
    setSelectedCities([]);
    setSelectedDomains([]);
    setVerificationFilter("all");
    setStipendFilter("all");
    setCurrentPage(1);
  }

  const trackedRows = useMemo(() => {
    return applications
      .map((application) => ({
        application,
        internship: internshipsById.get(application.internship_id) ?? null,
      }))
      .filter(
        (row): row is { application: Application; internship: Internship } =>
          row.internship !== null &&
          !dismissedUrls.has(row.internship.apply_url.trim())
      );
  }, [applications, internshipsById, dismissedUrls]);

  const stageCounts = useMemo(() => {
    const counts: Record<StageFilter, number> = {
      all: trackedRows.length,
      saved: 0,
      applied: 0,
      shortlisted: 0,
      offer: 0,
      rejected: 0,
    };
    for (const row of trackedRows) {
      counts[row.application.stage] += 1;
    }
    return counts;
  }, [trackedRows]);

  const filteredTrackedRows = useMemo(() => {
    const filtered =
      stageFilter === "all"
        ? trackedRows
        : trackedRows.filter((row) => row.application.stage === stageFilter);

    return [...filtered].sort((a, b) => {
      const aTime = Date.parse(a.application.created_at) || 0;
      const bTime = Date.parse(b.application.created_at) || 0;
      return addedSortOrder === "newest" ? bTime - aTime : aTime - bTime;
    });
  }, [trackedRows, stageFilter, addedSortOrder]);

  const selectedInternship = selectedInternshipId
    ? internshipsById.get(selectedInternshipId) ?? null
    : null;

  const sortedCycles = useMemo(() => {
    return [...cycles].sort((a, b) => {
      const monthDiff =
        getMonthSortOrder(a.typical_open_month) -
        getMonthSortOrder(b.typical_open_month);
      if (monthDiff !== 0) return monthDiff;
      return a.company.localeCompare(b.company);
    });
  }, [cycles]);
  const selectedApplication = selectedInternshipId
    ? applicationsByInternshipId.get(selectedInternshipId) ?? null
    : null;

  function openDrawer(internship: Internship) {
    setSelectedInternshipId(internship.id);
    setDrawerOpen(true);
  }

  const showTransientNotice = useCallback((message: string) => {
    setInlineNotice(message);
    window.setTimeout(() => {
      setInlineNotice((prev) => (prev === message ? null : prev));
    }, 2400);
  }, []);

  const handleUpsertApplication = useCallback(
    async (
      internshipId: string,
      stage: ApplicationStage,
      notes: string | null
    ) => {
      setBusyIds((prev) => ({ ...prev, [internshipId]: true }));
      try {
        const supabase = getSupabaseClient();
        const existing = applicationsByInternshipId.get(internshipId);
        const now = new Date().toISOString();

        if (existing) {
          const { data, error: updateError } = await supabase
            .from("applications")
            .update({ stage, notes, updated_at: now })
            .eq("id", existing.id)
            .select("*")
            .single();

          if (updateError) throw updateError;
          setApplications((prev) =>
            prev.map((row) =>
              row.id === existing.id ? (data as Application) : row
            )
          );
          showTransientNotice("Tracker updated");
        } else {
          const { data, error: insertError } = await supabase
            .from("applications")
            .insert({
              internship_id: internshipId,
              stage,
              notes,
              created_at: now,
              updated_at: now,
            })
            .select("*")
            .single();

          if (insertError) throw insertError;
          setApplications((prev) => [data as Application, ...prev]);
          showTransientNotice("Saved to My Tracker");
        }
      } finally {
        setBusyIds((prev) => ({ ...prev, [internshipId]: false }));
      }
    },
    [applicationsByInternshipId, showTransientNotice]
  );

  const handleRemoveApplication = useCallback(
    async (applicationId: string) => {
      const supabase = getSupabaseClient();
      const { error: deleteError } = await supabase
        .from("applications")
        .delete()
        .eq("id", applicationId);

      if (deleteError) throw deleteError;
      setApplications((prev) => prev.filter((row) => row.id !== applicationId));
      showTransientNotice("Removed from tracker");
    },
    [showTransientNotice]
  );

  const handleDismissInternship = useCallback(
    async (internship: Internship) => {
      const normalizedUrl = internship.apply_url.trim();
      const removedApplications = applications.filter(
        (row) => row.internship_id === internship.id
      );

      setBusyIds((prev) => ({ ...prev, [internship.id]: true }));
      try {
        const supabase = getSupabaseClient();
        const { error: dismissError } = await supabase
          .from("dismissed_internships")
          .upsert(
            {
              apply_url: normalizedUrl,
              company: internship.company,
              title: internship.role,
            },
            { onConflict: "apply_url" }
          );

        if (dismissError) throw dismissError;

        if (removedApplications.length > 0) {
          const { error: deleteError } = await supabase
            .from("applications")
            .delete()
            .eq("internship_id", internship.id);

          if (deleteError) throw deleteError;
        }

        setDismissedUrls((prev) => {
          const next = new Set(prev);
          next.add(normalizedUrl);
          return next;
        });

        if (removedApplications.length > 0) {
          setApplications((prev) =>
            prev.filter((row) => row.internship_id !== internship.id)
          );
        }

        if (selectedInternshipId === internship.id) {
          setDrawerOpen(false);
          setSelectedInternshipId(null);
        }

        if (undoTimerRef.current !== null) {
          window.clearTimeout(undoTimerRef.current);
        }
        setUndoToast({
          applyUrl: normalizedUrl,
          company: internship.company,
          role: internship.role,
          removedApplications,
        });
        undoTimerRef.current = window.setTimeout(() => {
          setUndoToast(null);
          undoTimerRef.current = null;
        }, 6000);
      } finally {
        setBusyIds((prev) => ({ ...prev, [internship.id]: false }));
      }
    },
    [applications, selectedInternshipId]
  );

  const handleUndoDismiss = useCallback(async () => {
    const toast = undoToast;
    if (!toast) return;

    if (undoTimerRef.current !== null) {
      window.clearTimeout(undoTimerRef.current);
      undoTimerRef.current = null;
    }
    setUndoToast(null);

    try {
      const supabase = getSupabaseClient();
      const { error: undoError } = await supabase
        .from("dismissed_internships")
        .delete()
        .eq("apply_url", toast.applyUrl);

      if (undoError) throw undoError;

      let restoredApplications: Application[] = [];
      if (toast.removedApplications.length > 0) {
        const { data, error: restoreError } = await supabase
          .from("applications")
          .insert(toast.removedApplications)
          .select("*");

        if (restoreError) throw restoreError;
        restoredApplications = (data ?? toast.removedApplications) as Application[];
      }

      setDismissedUrls((prev) => {
        const next = new Set(prev);
        next.delete(toast.applyUrl);
        return next;
      });

      if (restoredApplications.length > 0) {
        setApplications((prev) => {
          const existingIds = new Set(prev.map((row) => row.id));
          const merged = [
            ...restoredApplications.filter((row) => !existingIds.has(row.id)),
            ...prev,
          ];
          return merged;
        });
      }

      showTransientNotice(`Restored ${toast.company}`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not undo dismissal."
      );
    }
  }, [undoToast, showTransientNotice]);

  async function handleRowDismiss(
    event: React.MouseEvent,
    internship: Internship
  ) {
    event.stopPropagation();
    try {
      await handleDismissInternship(internship);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not dismiss internship."
      );
    }
  }

  const handleApplyEmailStatus = useCallback(
    async (
      internshipId: string,
      status: ParsedEmailStatus,
      company: string
    ) => {
      const existing = applicationsByInternshipId.get(internshipId);
      await handleUpsertApplication(
        internshipId,
        status,
        existing?.notes ?? null
      );
      showTransientNotice(
        `${company} marked ${status === "shortlisted" ? "Shortlisted" : "Rejected"}`
      );
    },
    [applicationsByInternshipId, handleUpsertApplication, showTransientNotice]
  );

  async function handleQuickSave(
    event: React.MouseEvent,
    internship: Internship
  ) {
    event.stopPropagation();
    try {
      await handleUpsertApplication(internship.id, "saved", null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not save internship."
      );
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-8 sm:px-6 lg:px-8">
      {/* Header */}
      <header className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Internship Tracker
          </h1>
          <p className="max-w-2xl text-sm text-muted-foreground">
            Open roles, predictable hiring windows, and your personal
            application pipeline in one local dashboard.
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          {inlineNotice && (
            <span
              role="status"
              className="text-xs font-medium whitespace-nowrap text-emerald-700 dark:text-emerald-300"
            >
              {inlineNotice}
            </span>
          )}
          {lastUpdatedAt && (
            <Tooltip>
              <TooltipTrigger
                render={
                  <span
                    tabIndex={0}
                    className="cursor-default text-xs whitespace-nowrap text-muted-foreground tabular-nums focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  />
                }
              >
                Last updated {formatRelativeTime(lastUpdatedAt)}
              </TooltipTrigger>
              <TooltipContent className="text-xs tabular-nums">
                Last updated {formatFullDateTime(lastUpdatedAt)}
              </TooltipContent>
            </Tooltip>
          )}
          <Tooltip>
            <TooltipTrigger
              render={
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={loadData}
                  disabled={loading}
                />
              }
            >
              <RefreshCw
                className={cn("size-3.5", loading && "animate-spin")}
              />
              Refresh
            </TooltipTrigger>
            <TooltipContent className="text-xs">
              Reloads the latest data from Supabase (scraping runs
              automatically daily at 12:00 noon IST via GitHub Actions).
            </TooltipContent>
          </Tooltip>
        </div>
      </header>

      {/* Error banner */}
      {error && (
        <div
          role="alert"
          className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
        >
          <span>{error}</span>
          <Button
            type="button"
            variant="outline"
            size="xs"
            onClick={loadData}
          >
            Retry
          </Button>
        </div>
      )}

      {/* 3-Tab Dashboard */}
      <Tabs
        value={activeTab}
        onValueChange={(value) => setActiveTab(value as TabValue)}
        className="flex flex-1 flex-col gap-5"
      >
        <div className="border-b">
          <TabsList variant="line" className="h-10 gap-4 px-0">
            <TabsTrigger value="open" className="px-1 text-sm">
              Open Now
              <span className="ml-1 rounded-full bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground tabular-nums">
                {openInternships.length}
              </span>
            </TabsTrigger>
            <TabsTrigger value="upcoming" className="px-1 text-sm">
              Upcoming
              <span className="ml-1 rounded-full bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground tabular-nums">
                {cycles.length}
              </span>
            </TabsTrigger>
            <TabsTrigger value="tracker" className="px-1 text-sm">
              My Tracker
              <span className="ml-1 rounded-full bg-muted px-1.5 py-0.5 text-[11px] font-medium text-muted-foreground tabular-nums">
                {trackedRows.length}
              </span>
            </TabsTrigger>
          </TabsList>
        </div>

        {/* TAB 1: OPEN NOW */}
        <TabsContent value="open" className="space-y-4">
          {/* Dynamic Filter Toolbar */}
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
              <div className="relative w-full min-w-[160px] sm:w-44 lg:w-[172px] shrink-0">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setCurrentPage(1);
                  }}
                  placeholder="Search company..."
                  aria-label="Search internships"
                  className="h-8 bg-card pl-8 text-sm"
                />
              </div>

              <MultiSelectFilter
                options={cityOptions}
                selected={selectedCities}
                onChange={(next) => {
                  setSelectedCities(next);
                  setCurrentPage(1);
                }}
                allLabel="All Cities"
                pluralLabel="Cities"
                ariaLabel="Filter by city or remote"
                popupAriaLabel="City and remote filter options"
                groupAriaLabel="Cities and Remote"
                searchPlaceholder="Filter cities..."
                searchAriaLabel="Search cities"
                emptyLabel="No matching cities"
                triggerClassName="w-[130px] max-w-[152px]"
              />

              <DomainFilter
                options={domainOptions}
                selected={selectedDomains}
                onChange={(next) => {
                  setSelectedDomains(next);
                  setCurrentPage(1);
                }}
              />

              <button
                type="button"
                aria-pressed={startupsOnly}
                onClick={() => {
                  setStartupsOnly((prev) => !prev);
                  setCurrentPage(1);
                }}
                className={cn(
                  "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium whitespace-nowrap transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                  startupsOnly
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-muted-foreground hover:bg-muted hover:text-foreground"
                )}
              >
                <Rocket className="size-3.5" />
                <span>Startups Only</span>
                <span
                  className={cn(
                    "tabular-nums text-[11px]",
                    startupsOnly
                      ? "text-primary-foreground/80"
                      : "text-muted-foreground"
                  )}
                >
                  {startupOpenCount}
                </span>
              </button>

              <Select
                items={STIPEND_ITEMS}
                value={stipendFilter}
                onValueChange={(value) => {
                  setStipendFilter((value as StipendFilter) ?? "all");
                  setCurrentPage(1);
                }}
              >
                <SelectTrigger
                  aria-label="Filter by compensation"
                  className="h-8 w-[158px] max-w-[172px] shrink-0 bg-card text-sm"
                >
                  <SelectValue placeholder="All compensation" />
                </SelectTrigger>
                <SelectContent>
                  {STIPEND_ITEMS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select
                items={VERIFICATION_ITEMS}
                value={verificationFilter}
                onValueChange={(value) => {
                  setVerificationFilter((value as VerificationFilter) ?? "all");
                  setCurrentPage(1);
                }}
              >
                <SelectTrigger
                  aria-label="Filter by verification status"
                  className="h-8 w-[126px] max-w-[144px] shrink-0 bg-card text-sm"
                >
                  <SelectValue placeholder="All statuses" />
                </SelectTrigger>
                <SelectContent>
                  {VERIFICATION_ITEMS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              {hasActiveFilters && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={clearFilters}
                  className="shrink-0 text-muted-foreground hover:text-foreground"
                >
                  <X className="size-3.5" />
                  Clear
                </Button>
              )}
            </div>

            <div className="flex shrink-0 items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground tabular-nums lg:h-8 lg:self-start">
              <SlidersHorizontal className="size-3.5" />
              <span>
                Showing {filteredOpenInternships.length} of{" "}
                {openInternships.length} open
              </span>
            </div>
          </div>

          {/* Open Internships Table */}
          <div
            ref={openTableRef}
            className="scroll-mt-4 overflow-hidden rounded-lg border bg-card"
          >
            <Table className="lg:table-fixed">
              <TableHeader>
                <TableRow className="bg-muted/40 hover:bg-muted/40">
                  <TableHead className="w-[24%] pl-4">Company & Role</TableHead>
                  <TableHead className="w-[13%]">Location</TableHead>
                  <TableHead className="w-[12%]">Domain</TableHead>
                  <TableHead className="w-[10%]">Stipend</TableHead>
                  <TableHead
                    className="w-[11%]"
                    aria-sort="descending"
                    title="Sorted newest first by posting date (falls back to added date)"
                  >
                    <span className="inline-flex items-center gap-1">
                      <span>Posted</span>
                      <ArrowDown className="size-3.5 text-muted-foreground" />
                    </span>
                  </TableHead>
                  <TableHead className="w-[12%]">Verification</TableHead>
                  <TableHead className="w-[18%] pr-4 text-right">
                    Tracker
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {loading ? (
                  Array.from({ length: 5 }).map((_, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="pl-4 py-3.5">
                        <Skeleton className="mb-1.5 h-4 w-28" />
                        <Skeleton className="h-3.5 w-52" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-4 w-24" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-5 w-16 rounded-full" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-4 w-20" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="mb-1 h-3.5 w-14" />
                        <Skeleton className="h-3 w-10" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-5 w-20 rounded-full" />
                      </TableCell>
                      <TableCell className="pr-4 text-right">
                        <Skeleton className="ml-auto h-7 w-16" />
                      </TableCell>
                    </TableRow>
                  ))
                ) : filteredOpenInternships.length === 0 ? (
                  <TableRow className="hover:bg-transparent">
                    <TableCell colSpan={7} className="py-12 text-center">
                      <div className="mx-auto flex max-w-sm flex-col items-center gap-2">
                        <p className="text-sm font-medium text-foreground">
                          {hasActiveFilters
                            ? "No internships match your filters"
                            : "No open internships indexed yet"}
                        </p>
                        <p className="text-xs leading-relaxed text-muted-foreground">
                          {hasActiveFilters
                            ? "Try broadening your search or resetting the location, domain, startup, compensation, or verification filters."
                            : "Run the Python collector in Milestone 3 to pull live listings into Supabase."}
                        </p>
                        {hasActiveFilters && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={clearFilters}
                            className="mt-1"
                          >
                            Reset filters
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ) : (
                  paginatedOpenInternships.map((internship) => {
                    const tracked = applicationsByInternshipId.get(
                      internship.id
                    );
                    const isBusy = Boolean(busyIds[internship.id]);
                    return (
                      <TableRow
                        key={internship.id}
                        tabIndex={0}
                        onClick={() => openDrawer(internship)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            openDrawer(internship);
                          }
                        }}
                        className="cursor-pointer transition-colors hover:bg-muted/45 focus-visible:bg-muted/50 focus-visible:outline-none"
                      >
                        <TableCell className="py-3 pl-4 align-middle whitespace-normal break-words">
                          <div className="font-medium text-foreground">
                            {internship.company}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {internship.role}
                          </div>
                        </TableCell>
                        <TableCell className="text-sm text-foreground/90 whitespace-normal break-words">
                          {internship.location}
                        </TableCell>
                        <TableCell className="whitespace-normal">
                          {internship.domain ? (
                            <Badge
                              variant="secondary"
                              title={internship.domain}
                              className="max-w-full truncate rounded-md text-[11px] font-medium"
                            >
                              {internship.domain}
                            </Badge>
                          ) : (
                            <span className="text-xs text-muted-foreground">
                              —
                            </span>
                          )}
                        </TableCell>
                        <TableCell className="text-sm text-foreground/90 whitespace-normal break-words tabular-nums">
                          {internship.stipend ?? (
                            <span className="text-xs text-muted-foreground">
                              Not listed
                            </span>
                          )}
                        </TableCell>
                        <TableCell className="whitespace-nowrap tabular-nums">
                          {(() => {
                            const hasPostedAt = Boolean(
                              internship.posted_at &&
                                !Number.isNaN(Date.parse(internship.posted_at))
                            );
                            const displayIso = hasPostedAt
                              ? (internship.posted_at as string)
                              : internship.created_at;
                            return (
                              <Tooltip>
                                <TooltipTrigger
                                  render={
                                    <div className="inline-flex flex-col leading-tight">
                                      <span className="text-xs font-medium text-foreground/90">
                                        {formatTrackedDateCompact(displayIso)}
                                      </span>
                                      <span className="text-[11px] text-muted-foreground">
                                        {hasPostedAt ? "Posted" : "Added"}
                                      </span>
                                    </div>
                                  }
                                />
                                <TooltipContent className="text-xs tabular-nums">
                                  {hasPostedAt ? (
                                    <div className="space-y-0.5">
                                      <div>
                                        Posted {formatFullDateTime(displayIso)}
                                      </div>
                                      <div className="opacity-80">
                                        Added{" "}
                                        {formatFullDateTime(
                                          internship.created_at
                                        )}
                                      </div>
                                    </div>
                                  ) : (
                                    <div>
                                      Added{" "}
                                      {formatFullDateTime(
                                        internship.created_at
                                      )}
                                    </div>
                                  )}
                                </TooltipContent>
                              </Tooltip>
                            );
                          })()}
                        </TableCell>
                        <TableCell>
                          <VerificationBadge
                            status={internship.verification_status}
                          />
                        </TableCell>
                        <TableCell className="pr-4 text-right whitespace-nowrap">
                          <div className="inline-flex items-center justify-end gap-1.5">
                            {tracked ? (
                              <StageBadge
                                stage={tracked.stage}
                                trackedAt={tracked.created_at}
                              />
                            ) : (
                              <Button
                                type="button"
                                variant="outline"
                                size="xs"
                                disabled={isBusy}
                                onClick={(e) => handleQuickSave(e, internship)}
                              >
                                <Bookmark className="size-3" />
                                {isBusy ? "Saving..." : "Save"}
                              </Button>
                            )}
                            <Tooltip>
                              <TooltipTrigger
                                render={
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="icon-xs"
                                    disabled={isBusy}
                                    aria-label={`Dismiss ${internship.company} — ${internship.role}`}
                                    onClick={(e) =>
                                      handleRowDismiss(e, internship)
                                    }
                                    onKeyDown={(e) => {
                                      if (e.key === "Enter" || e.key === " ") {
                                        e.stopPropagation();
                                      }
                                    }}
                                    className="text-muted-foreground/70 hover:bg-destructive/10 hover:text-destructive"
                                  />
                                }
                              >
                                <X className="size-3.5" />
                              </TooltipTrigger>
                              <TooltipContent className="text-xs">
                                Dismiss permanently
                              </TooltipContent>
                            </Tooltip>
                          </div>
                        </TableCell>
                      </TableRow>
                    );
                  })
                )}
              </TableBody>
            </Table>
          </div>

          {/* Pagination Bar */}
          {!loading && filteredOpenInternships.length > 0 && (
            <div className="flex flex-col items-center justify-between gap-3 pt-1 sm:flex-row">
              <p className="text-xs text-muted-foreground tabular-nums">
                Showing{" "}
                <span className="font-medium text-foreground">
                  {pageRangeStart}–{pageRangeEnd}
                </span>{" "}
                of{" "}
                <span className="font-medium text-foreground">
                  {filteredOpenInternships.length}
                </span>
              </p>

              <nav
                aria-label="Open internships pagination"
                className="flex flex-wrap items-center justify-center gap-1"
              >
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => goToPage(safeCurrentPage - 1)}
                  disabled={safeCurrentPage <= 1}
                  aria-label="Go to previous page"
                  className="bg-card"
                >
                  <ChevronLeft className="size-3.5" />
                  <span>Previous</span>
                </Button>

                {paginationItems.map((item, idx) =>
                  item === "ellipsis" ? (
                    <span
                      key={`ellipsis-${idx}`}
                      aria-hidden="true"
                      className="flex size-7 items-center justify-center text-muted-foreground"
                    >
                      <MoreHorizontal className="size-3.5" />
                    </span>
                  ) : (
                    <Button
                      key={item}
                      type="button"
                      variant={item === safeCurrentPage ? "default" : "ghost"}
                      size="icon-sm"
                      onClick={() => goToPage(item)}
                      aria-label={`Page ${item}`}
                      aria-current={item === safeCurrentPage ? "page" : undefined}
                      className="tabular-nums text-xs"
                    >
                      {item}
                    </Button>
                  )
                )}

                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => goToPage(safeCurrentPage + 1)}
                  disabled={safeCurrentPage >= totalOpenPages}
                  aria-label="Go to next page"
                  className="bg-card"
                >
                  <span>Next</span>
                  <ChevronRight className="size-3.5" />
                </Button>
              </nav>
            </div>
          )}
        </TabsContent>

        {/* TAB 2: UPCOMING */}
        <TabsContent value="upcoming" className="space-y-4">
          {loading ? (
            <div className="overflow-hidden rounded-lg border bg-card p-6 space-y-3">
              <Skeleton className="h-4 w-48" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-3/4" />
            </div>
          ) : cycles.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-card px-6 py-14 text-center">
              <div className="mb-3 flex size-10 items-center justify-center rounded-full bg-muted text-muted-foreground">
                <CalendarClock className="size-5" />
              </div>
              <h2 className="text-sm font-semibold text-foreground">
                No upcoming hiring cycles seeded yet
              </h2>
              <p className="mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
                Predictable big-company opening windows (for example, roles that
                usually open in August or September) will appear here once the{" "}
                <code className="rounded bg-muted px-1 py-0.5 font-mono text-[11px]">
                  historical_cycles
                </code>{" "}
                table is populated in Milestone 4.
              </p>
            </div>
          ) : (
            <div className="overflow-hidden rounded-lg border bg-card">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/40 hover:bg-muted/40">
                    <TableHead className="pl-4">Company</TableHead>
                    <TableHead>Typical Opening Window</TableHead>
                    <TableHead>Domain</TableHead>
                    <TableHead>Notes</TableHead>
                    <TableHead className="pr-4 text-right">Careers</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {sortedCycles.map((cycle) => (
                    <TableRow key={cycle.id}>
                      <TableCell className="pl-4 font-medium text-foreground">
                        {cycle.company}
                      </TableCell>
                      <TableCell className="text-sm tabular-nums">
                        {cycle.typical_open_month}
                      </TableCell>
                      <TableCell>
                        {cycle.domain ? (
                          <Badge
                            variant="secondary"
                            className="rounded-md text-[11px]"
                          >
                            {cycle.domain}
                          </Badge>
                        ) : (
                          <span className="text-xs text-muted-foreground">
                            —
                          </span>
                        )}
                      </TableCell>
                      <TableCell className="max-w-md whitespace-normal break-words text-xs text-muted-foreground">
                        {cycle.notes ?? "—"}
                      </TableCell>
                      <TableCell className="pr-4 text-right">
                        {cycle.careers_url ? (
                          <a
                            href={cycle.careers_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs font-medium text-foreground underline-offset-4 hover:underline"
                          >
                            {getCompanyHostname(cycle.careers_url)}
                            <ExternalLink className="size-3" />
                          </a>
                        ) : (
                          <span className="text-xs text-muted-foreground">
                            —
                          </span>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </TabsContent>

        {/* TAB 3: MY TRACKER */}
        <TabsContent value="tracker" className="space-y-4">
          {/* Inline stage filter pills + Paste Email Text action */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              {(
                [
                  { value: "all", label: "All" },
                  ...APPLICATION_STAGES.map((s) => ({
                    value: s.value,
                    label: s.label,
                  })),
                ] as { value: StageFilter; label: string }[]
              ).map((item) => {
                const active = stageFilter === item.value;
                return (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => setStageFilter(item.value)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                      active
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-card text-muted-foreground hover:bg-muted hover:text-foreground"
                    )}
                  >
                    <span>{item.label}</span>
                    <span
                      className={cn(
                        "tabular-nums text-[11px]",
                        active
                          ? "text-primary-foreground/80"
                          : "text-muted-foreground"
                      )}
                    >
                      {stageCounts[item.value]}
                    </span>
                  </button>
                );
              })}
            </div>

            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setEmailModalOpen(true)}
            >
              <Mail className="size-3.5" />
              Paste Email Text
            </Button>
          </div>

          <div className="overflow-hidden rounded-lg border bg-card">
            <Table className="lg:table-fixed">
              <TableHeader>
                <TableRow className="bg-muted/40 hover:bg-muted/40">
                  <TableHead className="w-[26%] pl-4">Company & Role</TableHead>
                  <TableHead className="w-[15%]">Location</TableHead>
                  <TableHead className="w-[15%]">Stage</TableHead>
                  <TableHead className="w-[16%]">Notes</TableHead>
                  <TableHead
                    className="w-[14%]"
                    aria-sort={
                      addedSortOrder === "newest" ? "descending" : "ascending"
                    }
                  >
                    <button
                      type="button"
                      onClick={() =>
                        setAddedSortOrder((prev) =>
                          prev === "newest" ? "oldest" : "newest"
                        )
                      }
                      className="inline-flex items-center gap-1 rounded-sm text-left font-medium transition-colors hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                      title={
                        addedSortOrder === "newest"
                          ? "Sorted newest first. Click to sort oldest first."
                          : "Sorted oldest first. Click to sort newest first."
                      }
                    >
                      <span>Added</span>
                      {addedSortOrder === "newest" ? (
                        <ArrowDown className="size-3.5 text-muted-foreground" />
                      ) : (
                        <ArrowUp className="size-3.5 text-muted-foreground" />
                      )}
                    </button>
                  </TableHead>
                  <TableHead className="w-[14%] pr-4 text-right">
                    Updated
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {loading ? (
                  Array.from({ length: 3 }).map((_, idx) => (
                    <TableRow key={idx}>
                      <TableCell className="pl-4 py-3.5">
                        <Skeleton className="mb-1.5 h-4 w-28" />
                        <Skeleton className="h-3.5 w-44" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-4 w-24" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-7 w-28" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="h-4 w-32" />
                      </TableCell>
                      <TableCell>
                        <Skeleton className="mb-1 h-3.5 w-20" />
                        <Skeleton className="h-3 w-12" />
                      </TableCell>
                      <TableCell className="pr-4 text-right">
                        <Skeleton className="ml-auto h-4 w-16" />
                      </TableCell>
                    </TableRow>
                  ))
                ) : filteredTrackedRows.length === 0 ? (
                  <TableRow className="hover:bg-transparent">
                    <TableCell colSpan={6} className="py-12 text-center">
                      <div className="mx-auto flex max-w-sm flex-col items-center gap-2">
                        <p className="text-sm font-medium text-foreground">
                          {stageFilter === "all"
                            ? "Your tracker is empty"
                            : `No applications in ${stageFilter}`}
                        </p>
                        <p className="text-xs leading-relaxed text-muted-foreground">
                          {stageFilter === "all"
                            ? "Click Save on any listing in Open Now, or open a role drawer to track your progress and notes."
                            : "Switch back to All stages to see your other tracked applications."}
                        </p>
                        {stageFilter === "all" ? (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setActiveTab("open")}
                            className="mt-1"
                          >
                            Browse Open Now
                          </Button>
                        ) : (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => setStageFilter("all")}
                            className="mt-1"
                          >
                            Show all stages
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ) : (
                  filteredTrackedRows.map(({ application, internship }) => {
                    const isBusy = Boolean(busyIds[internship.id]);
                    return (
                      <TableRow
                        key={application.id}
                        tabIndex={0}
                        onClick={() => openDrawer(internship)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            openDrawer(internship);
                          }
                        }}
                        className="cursor-pointer transition-colors hover:bg-muted/45 focus-visible:bg-muted/50 focus-visible:outline-none"
                      >
                        <TableCell className="py-3 pl-4 align-middle whitespace-normal break-words">
                          <div className="font-medium text-foreground">
                            {internship.company}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {internship.role}
                          </div>
                        </TableCell>
                        <TableCell className="text-sm text-foreground/90 whitespace-normal break-words">
                          {internship.location}
                        </TableCell>
                        <TableCell onClick={(e) => e.stopPropagation()}>
                          <Select
                            items={INLINE_STAGE_ITEMS}
                            value={application.stage}
                            disabled={isBusy}
                            onValueChange={(value) => {
                              if (!value) return;
                              handleUpsertApplication(
                                internship.id,
                                value as ApplicationStage,
                                application.notes
                              ).catch((err) => {
                                setError(
                                  err instanceof Error
                                    ? err.message
                                    : "Could not update stage."
                                );
                              });
                            }}
                          >
                            <SelectTrigger
                              aria-label={`Stage for ${internship.company}`}
                              className="h-7 w-full min-w-[116px] bg-card text-xs"
                            >
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {INLINE_STAGE_ITEMS.map((item) => (
                                <SelectItem key={item.value} value={item.value}>
                                  {item.label}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </TableCell>
                        <TableCell className="truncate text-xs text-muted-foreground">
                          {application.notes?.trim() || "Click row to add notes"}
                        </TableCell>
                        <TableCell className="whitespace-nowrap tabular-nums">
                          <Tooltip>
                            <TooltipTrigger
                              render={
                                <div className="inline-flex flex-col leading-tight">
                                  <span className="text-xs font-medium text-foreground/90">
                                    {formatTrackedDate(application.created_at)}
                                  </span>
                                  <span className="text-[11px] text-muted-foreground">
                                    {formatRelativeTime(application.created_at)}
                                  </span>
                                </div>
                              }
                            />
                            <TooltipContent className="text-xs tabular-nums">
                              Added {formatFullDateTime(application.created_at)}
                            </TooltipContent>
                          </Tooltip>
                        </TableCell>
                        <TableCell className="pr-4 text-right text-xs whitespace-nowrap text-muted-foreground tabular-nums">
                          <div className="inline-flex items-center justify-end gap-1.5">
                            <span>{formatShortDate(application.updated_at)}</span>
                            <Tooltip>
                              <TooltipTrigger
                                render={
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="icon-xs"
                                    disabled={isBusy}
                                    aria-label={`Dismiss ${internship.company} — ${internship.role}`}
                                    onClick={(e) =>
                                      handleRowDismiss(e, internship)
                                    }
                                    onKeyDown={(e) => {
                                      if (e.key === "Enter" || e.key === " ") {
                                        e.stopPropagation();
                                      }
                                    }}
                                    className="text-muted-foreground/70 hover:bg-destructive/10 hover:text-destructive"
                                  />
                                }
                              >
                                <X className="size-3.5" />
                              </TooltipTrigger>
                              <TooltipContent className="text-xs">
                                Dismiss permanently
                              </TooltipContent>
                            </Tooltip>
                          </div>
                        </TableCell>
                      </TableRow>
                    );
                  })
                )}
              </TableBody>
            </Table>
          </div>
        </TabsContent>
      </Tabs>

      {/* Detail Side-Drawer */}
      <InternshipDrawer
        internship={selectedInternship}
        application={selectedApplication}
        open={drawerOpen}
        onOpenChange={setDrawerOpen}
        onUpsertApplication={handleUpsertApplication}
        onRemoveApplication={handleRemoveApplication}
        onDismissInternship={handleDismissInternship}
      />

      {/* Paste Email Text Modal */}
      <PasteEmailModal
        open={emailModalOpen}
        onOpenChange={setEmailModalOpen}
        trackedRows={trackedRows}
        onApplyStatus={handleApplyEmailStatus}
      />

      {/* Undo Dismiss Toast */}
      {undoToast && (
        <div
          role="status"
          aria-live="polite"
          className="fixed right-4 bottom-4 z-50 flex max-w-sm items-center gap-3 rounded-lg border bg-card px-3.5 py-2.5 text-sm shadow-lg"
        >
          <span className="truncate text-foreground">
            Dismissed <span className="font-medium">{undoToast.company}</span>
          </span>
          <Button
            type="button"
            variant="outline"
            size="xs"
            onClick={handleUndoDismiss}
            className="shrink-0"
          >
            Undo
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-label="Close notification"
            onClick={() => {
              if (undoTimerRef.current !== null) {
                window.clearTimeout(undoTimerRef.current);
                undoTimerRef.current = null;
              }
              setUndoToast(null);
            }}
            className="shrink-0 text-muted-foreground hover:text-foreground"
          >
            <X className="size-3.5" />
          </Button>
        </div>
      )}
    </div>
  );
}
