"use client";

import {
  MultiSelectFilter,
  type MultiSelectFilterOption,
} from "./multi-select-filter";

export type DomainFilterOption = MultiSelectFilterOption;

interface DomainFilterProps {
  options: DomainFilterOption[];
  selected: string[];
  onChange: (next: string[]) => void;
}

export function DomainFilter({
  options,
  selected,
  onChange,
}: DomainFilterProps) {
  return (
    <MultiSelectFilter
      options={options}
      selected={selected}
      onChange={onChange}
      allLabel="All domains"
      pluralLabel="Domains"
      ariaLabel="Filter by domain"
      popupAriaLabel="Domain filter options"
      groupAriaLabel="Domains"
      searchPlaceholder="Filter domains..."
      searchAriaLabel="Search domains"
      emptyLabel="No matching domains"
      triggerClassName="w-[142px] max-w-[160px]"
    />
  );
}
