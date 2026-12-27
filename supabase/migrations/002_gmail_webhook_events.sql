-- v1.2: Gmail webhook deduplication and processing log

create table if not exists public.gmail_webhook_events (
  id uuid primary key default gen_random_uuid(),
  message_id text not null unique,
  sender text,
  subject text,
  email_date timestamptz,
  detected_company text,
  detected_status text check (
    detected_status is null
    or detected_status in ('shortlisted', 'rejected')
  ),
  matched boolean not null default false,
  action text not null default 'processing' check (
    action in (
      'processing',
      'updated_application',
      'inserted_application',
      'pending_unmatched',
      'ignored_no_status'
    )
  ),
  application_id uuid references public.applications(id) on delete set null,
  internship_id uuid references public.internships(id) on delete set null,
  created_at timestamptz not null default now(),
  processed_at timestamptz
);

create index if not exists idx_gmail_webhook_events_application_id
  on public.gmail_webhook_events (application_id)
  where application_id is not null;

create index if not exists idx_gmail_webhook_events_internship_id
  on public.gmail_webhook_events (internship_id)
  where internship_id is not null;

-- Enable RLS with open policy matching single-user V1 convention (001_init.sql)
alter table public.gmail_webhook_events enable row level security;

create policy "Allow public access on gmail_webhook_events"
  on public.gmail_webhook_events for all using (true) with check (true);
