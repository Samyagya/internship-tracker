-- v1.7: Add source_type column to distinguish startup sources from general feeds,
-- backfill existing ATS board rows, and index open startup listings newest-first.

alter table public.internships
  add column if not exists source_type text not null default 'general'
  check (source_type in ('general', 'startup'));

-- Backfill existing direct ATS board rows (Greenhouse, Lever, Ashby) as startup.
update public.internships
set source_type = 'startup'
where source_type = 'general'
  and (
    source_repo like 'https://boards.greenhouse.io/%'
    or source_repo like 'https://jobs.lever.co/%'
    or source_repo like 'https://jobs.ashbyhq.com/%'
  );

create index if not exists internships_open_startup_effective_posted_idx
  on public.internships (effective_posted_at desc, created_at desc, id desc)
  where status = 'open' and source_type = 'startup';
