"use client";

import { useMemo, useState } from "react";
import { Popover } from "@base-ui/react/popover";
import { Check, ChevronDown, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

export interface MultiSelectFilterOption {
  value: string;
  label: string;
  count: number;
}

export interface MultiSelectFilterProps {
  options: MultiSelectFilterOption[];
  selected: string[];
  onChange: (next: string[]) => void;
  allLabel: string;
  pluralLabel: string;
  ariaLabel: string;
  popupAriaLabel: string;
  groupAriaLabel: string;
  searchPlaceholder: string;
  searchAriaLabel: string;
  emptyLabel: string;
  triggerClassName?: string;
}

export function MultiSelectFilter({
  options,
  selected,
  onChange,
  allLabel,
  pluralLabel,
  ariaLabel,
  popupAriaLabel,
  groupAriaLabel,
  searchPlaceholder,
  searchAriaLabel,
  emptyLabel,
  triggerClassName,
}: MultiSelectFilterProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");

  const selectedSet = useMemo(() => new Set(selected), [selected]);

  const filteredOptions = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter((opt) => opt.label.toLowerCase().includes(q));
  }, [options, query]);

  const triggerLabel =
    selected.length === 0
      ? allLabel
      : selected.length === 1
        ? selected[0]
        : pluralLabel;

  function toggleValue(value: string) {
    if (selectedSet.has(value)) {
      onChange(selected.filter((item) => item !== value));
    } else {
      onChange([...selected, value]);
    }
  }

  return (
    <Popover.Root
      open={open}
      onOpenChange={(nextOpen) => {
        setOpen(nextOpen);
        if (!nextOpen) setQuery("");
      }}
    >
      <Popover.Trigger
        aria-label={ariaLabel}
        className={cn(
          "flex h-8 w-[140px] max-w-[164px] shrink-0 items-center justify-between gap-1.5 rounded-lg border border-input bg-card px-2.5 text-sm whitespace-nowrap transition-colors outline-none select-none hover:bg-muted/40 focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 dark:bg-input/30 dark:hover:bg-input/50",
          selected.length > 0 && "border-primary/40 text-foreground",
          triggerClassName
        )}
      >
        <span className="flex min-w-0 flex-1 items-center gap-1.5">
          <span className="truncate text-left">{triggerLabel}</span>
          {selected.length > 1 && (
            <span className="shrink-0 rounded-full bg-primary/10 px-1.5 py-0.5 text-[10px] leading-none font-medium text-primary tabular-nums">
              {selected.length}
            </span>
          )}
        </span>
        <ChevronDown className="size-4 shrink-0 text-muted-foreground" />
      </Popover.Trigger>

      <Popover.Portal>
        <Popover.Positioner
          side="bottom"
          align="start"
          sideOffset={4}
          className="isolate z-50"
        >
          <Popover.Popup
            aria-label={popupAriaLabel}
            className="w-64 origin-(--transform-origin) overflow-hidden rounded-lg bg-popover text-popover-foreground shadow-md ring-1 ring-foreground/10 duration-100 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95"
          >
            {options.length > 6 && (
              <div className="border-b p-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    type="search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder={searchPlaceholder}
                    aria-label={searchAriaLabel}
                    className="h-7 bg-background pl-7 text-xs"
                  />
                </div>
              </div>
            )}

            <div
              role="group"
              aria-label={groupAriaLabel}
              className="max-h-72 overflow-y-auto p-1"
            >
              {filteredOptions.length === 0 ? (
                <p className="px-2 py-4 text-center text-xs text-muted-foreground">
                  {emptyLabel}
                </p>
              ) : (
                filteredOptions.map((option) => {
                  const isChecked = selectedSet.has(option.value);
                  return (
                    <button
                      key={option.value}
                      type="button"
                      role="checkbox"
                      aria-checked={isChecked}
                      onClick={() => toggleValue(option.value)}
                      className={cn(
                        "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors outline-none hover:bg-accent hover:text-accent-foreground focus-visible:bg-accent focus-visible:text-accent-foreground",
                        isChecked && "font-medium text-foreground"
                      )}
                    >
                      <span
                        aria-hidden="true"
                        className={cn(
                          "flex size-3.5 shrink-0 items-center justify-center rounded-[4px] border transition-colors",
                          isChecked
                            ? "border-primary bg-primary text-primary-foreground"
                            : "border-input bg-background"
                        )}
                      >
                        {isChecked && <Check className="size-2.5 stroke-[3]" />}
                      </span>
                      <span className="min-w-0 flex-1 truncate text-xs">
                        {option.label}
                      </span>
                      <span className="shrink-0 text-[11px] text-muted-foreground tabular-nums">
                        {option.count}
                      </span>
                    </button>
                  );
                })
              )}
            </div>

            {selected.length > 0 && (
              <div className="flex items-center justify-between border-t px-2.5 py-1.5">
                <span className="text-[11px] text-muted-foreground tabular-nums">
                  {selected.length} selected
                </span>
                <Button
                  type="button"
                  variant="ghost"
                  size="xs"
                  onClick={() => onChange([])}
                  className="h-6 px-1.5 text-[11px] text-muted-foreground hover:text-foreground"
                >
                  <X className="size-3" />
                  Clear
                </Button>
              </div>
            )}
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}
