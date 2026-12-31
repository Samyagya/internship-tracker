-- v1.6.2: Add nullable posted_at timestamp, generated effective_posted_at sort key, and backfill existing ISO dates

alter table public.internships
  add column if not exists posted_at timestamptz;

-- Backfill posted_at from ISO dates already captured in jd_summary
-- (internscan/FAANG "Posted: YYYY-MM-DD", Ashby "Published: YYYY-MM-DD", Greenhouse "Updated: YYYY-MM-DD")
update public.internships
set posted_at = (
  substring(jd_summary from '(?:Posted|Published|Updated):\s*(\d{4}-\d{2}-\d{2})')::date::timestamp at time zone 'UTC'
)
where posted_at is null
  and jd_summary ~ '(?:Posted|Published|Updated):\s*\d{4}-\d{2}-\d{2}';

-- Generated sort key matching `posted_at ?? created_at` for PostgREST ordering and indexing
alter table public.internships
  add column if not exists effective_posted_at timestamptz
  generated always as (coalesce(posted_at, created_at)) stored;

create index if not exists internships_open_effective_posted_idx
  on public.internships (effective_posted_at desc, created_at desc, id desc)
  where status = 'open';
