-- Team054 Job Dispatch & QC Schema (Supabase PostgreSQL)
-- Apply once to a fresh Supabase project.
-- Create users in Supabase Auth (disable public self-signup), then insert rows into public.profiles
-- with role in ('lead', 'qc', 'member').

begin;

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null check (length(trim(display_name)) between 1 and 80),
  role text not null check (role in ('lead', 'qc', 'member'))
);

create table public.jobs (
  id uuid primary key,
  title text not null check (length(trim(title)) between 1 and 120),
  clip_name text not null default '' check (length(clip_name) <= 80),
  mode text not null default 'ai_assisted' check (mode in ('ai_assisted', 'manual')),
  instructions text not null default '' check (length(instructions) <= 1000),
  assignee_id uuid not null references public.profiles(id),
  package_path text not null check (package_path = id::text || '/source.zip'),
  status text not null default 'assigned'
    check (status in ('assigned', 'submitted', 'changes_requested', 'approved', 'cancelled')),
  submission_path text,
  submission_report jsonb,
  work_minutes integer check (work_minutes is null or work_minutes between 0 and 10000),
  qc_minutes integer check (qc_minutes is null or qc_minutes between 0 and 10000),
  review_note text not null default '' check (length(review_note) <= 1000),
  reviewed_by uuid references public.profiles(id),
  submitted_at timestamptz,
  reviewed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index jobs_assignee_idx on public.jobs (assignee_id);
create index jobs_status_idx on public.jobs (status);
create index jobs_created_idx on public.jobs (created_at desc);
create index jobs_reviewed_by_idx on public.jobs (reviewed_by);

alter table public.profiles enable row level security;
alter table public.jobs enable row level security;

revoke all on public.profiles, public.jobs from anon, authenticated, public;
grant select on public.profiles, public.jobs to authenticated;
grant insert (id, title, clip_name, mode, instructions, assignee_id, package_path)
  on public.jobs to authenticated;

create schema if not exists team_private;
revoke all on schema team_private from public;
grant usage on schema team_private to authenticated;

create function team_private.is_lead() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.profiles where id = auth.uid() and role = 'lead'
  );
$$;

create function team_private.is_reviewer() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.profiles where id = auth.uid() and role in ('lead', 'qc')
  );
$$;

-- Avoid RLS recursion between jobs and storage.objects during INSERT.
create function team_private.package_exists_for_lead(object_path text) returns boolean
language sql stable security definer set search_path = '' as $$
  select (select team_private.is_lead()) and exists (
    select 1 from storage.objects o
    where o.bucket_id = 'team-packages' and o.name = object_path
  );
$$;

revoke all on function team_private.is_lead(),
  team_private.is_reviewer(),
  team_private.package_exists_for_lead(text) from public, anon;
grant execute on function team_private.is_lead(),
  team_private.is_reviewer(),
  team_private.package_exists_for_lead(text) to authenticated;

-- Table policies
create policy profiles_read on public.profiles for select to authenticated
  using (id = (select auth.uid()) or (select team_private.is_reviewer()));

create policy jobs_read on public.jobs for select to authenticated
  using (
    (assignee_id = (select auth.uid()) and status <> 'cancelled')
    or (select team_private.is_reviewer())
  );

create policy jobs_create on public.jobs for insert to authenticated with check (
  (select team_private.is_lead())
  and exists (select 1 from public.profiles p where p.id = assignee_id and p.role = 'member')
  and team_private.package_exists_for_lead(package_path)
);

-- Private storage buckets (Free tier safe limits)
insert into storage.buckets (id, name, public, file_size_limit)
values ('team-packages', 'team-packages', false, 50000000),
       ('team-submissions', 'team-submissions', false, 10000000);

create policy packages_read on storage.objects for select to authenticated using (
  bucket_id = 'team-packages' and (
    (select team_private.is_reviewer())
    or exists (
      select 1 from public.jobs j
      where j.package_path = name
        and j.assignee_id = (select auth.uid())
        and j.status <> 'cancelled'
    )
  )
);

create policy packages_upload on storage.objects for insert to authenticated with check (
  bucket_id = 'team-packages'
  and (select team_private.is_lead())
  and name ~ '^[a-f0-9-]{36}/source\.zip$'
);

-- Allow Lead to clean up orphan package uploads if job insert fails.
create policy packages_delete_orphan on storage.objects for delete to authenticated using (
  bucket_id = 'team-packages'
  and (select team_private.is_lead())
  and not exists (select 1 from public.jobs j where j.package_path = name)
);

create policy submissions_read on storage.objects for select to authenticated using (
  bucket_id = 'team-submissions' and (
    (select team_private.is_reviewer())
    or exists (
      select 1 from public.jobs j
      where j.submission_path = name
        and j.assignee_id = (select auth.uid())
        and j.status <> 'cancelled'
    )
  )
);

create policy submissions_upload on storage.objects for insert to authenticated with check (
  bucket_id = 'team-submissions'
  and name ~ '^[a-f0-9-]{36}/[a-f0-9-]{36}\.(xml|zip)$'
  and exists (
    select 1 from public.jobs j
    where j.id::text = (storage.foldername(name))[1]
      and j.assignee_id = (select auth.uid())
      and j.status in ('assigned', 'changes_requested')
  )
);

-- Workflow RPCs (state transitions enforced server-side)
create function public.submit_job(
  job_id uuid,
  object_path text,
  p_work_minutes integer default null,
  p_report jsonb default null
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if p_work_minutes is not null and (p_work_minutes < 0 or p_work_minutes > 10000) then
    raise exception 'Thời gian làm việc không hợp lệ' using errcode = '22023';
  end if;
  if p_report is not null and length(p_report::text) > 16384 then
    raise exception 'Báo cáo Auto-QC quá lớn' using errcode = '22023';
  end if;
  update public.jobs j
  set status = 'submitted',
      submission_path = object_path,
      work_minutes = coalesce(p_work_minutes, j.work_minutes),
      submission_report = p_report,
      submitted_at = now(),
      updated_at = now()
  where j.id = job_id
    and j.assignee_id = auth.uid()
    and j.status in ('assigned', 'changes_requested')
    and split_part(object_path, '/', 1) = j.id::text
    and exists (
      select 1 from storage.objects o
      where o.bucket_id = 'team-submissions'
        and o.name = object_path
        and o.owner_id = auth.uid()::text
    );
  if not found then
    raise exception 'Không thể nộp: việc không hợp lệ hoặc chưa upload file thành công' using errcode = '42501';
  end if;
end;
$$;

create function public.approve_job(
  job_id uuid,
  p_note text default '',
  p_qc_minutes integer default null
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not team_private.is_reviewer() then
    raise exception 'Chỉ Lead hoặc QC được duyệt' using errcode = '42501';
  end if;
  if p_qc_minutes is not null and (p_qc_minutes < 0 or p_qc_minutes > 10000) then
    raise exception 'Thời gian QC không hợp lệ' using errcode = '22023';
  end if;
  update public.jobs
  set status = 'approved',
      review_note = left(coalesce(trim(p_note), ''), 1000),
      qc_minutes = coalesce(p_qc_minutes, qc_minutes),
      reviewed_by = auth.uid(),
      reviewed_at = now(),
      updated_at = now()
  where id = job_id and status = 'submitted';
  if not found then
    raise exception 'Chưa có bản nộp ở trạng thái chờ duyệt' using errcode = '42501';
  end if;
end;
$$;

create function public.request_changes(
  job_id uuid,
  p_note text,
  p_qc_minutes integer default null
) returns void
language plpgsql security definer set search_path = '' as $$
declare
  cleaned text := trim(coalesce(p_note, ''));
begin
  if not team_private.is_reviewer() then
    raise exception 'Chỉ Lead hoặc QC được yêu cầu sửa lại' using errcode = '42501';
  end if;
  if length(cleaned) < 2 then
    raise exception 'Cần nhập ghi chú lỗi khi yêu cầu sửa lại' using errcode = '22023';
  end if;
  if p_qc_minutes is not null and (p_qc_minutes < 0 or p_qc_minutes > 10000) then
    raise exception 'Thời gian QC không hợp lệ' using errcode = '22023';
  end if;
  update public.jobs
  set status = 'changes_requested',
      review_note = left(cleaned, 1000),
      qc_minutes = coalesce(p_qc_minutes, qc_minutes),
      reviewed_by = auth.uid(),
      reviewed_at = now(),
      updated_at = now()
  where id = job_id and status = 'submitted';
  if not found then
    raise exception 'Chỉ yêu cầu sửa lại được với việc đang chờ duyệt' using errcode = '42501';
  end if;
end;
$$;

create function public.reassign_job(
  job_id uuid,
  new_assignee_id uuid
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not team_private.is_lead() then
    raise exception 'Chỉ Lead được đổi người nhận việc' using errcode = '42501';
  end if;
  if not exists (select 1 from public.profiles where id = new_assignee_id and role = 'member') then
    raise exception 'Người nhận mới phải có vai trò Member' using errcode = '22023';
  end if;
  update public.jobs
  set assignee_id = new_assignee_id,
      updated_at = now()
  where id = job_id and status in ('assigned', 'changes_requested');
  if not found then
    raise exception 'Chỉ đổi người nhận khi việc đang ở trạng thái Đã giao hoặc Cần sửa lại' using errcode = '42501';
  end if;
end;
$$;

create function public.cancel_job(
  job_id uuid,
  p_note text default ''
) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not team_private.is_lead() then
    raise exception 'Chỉ Lead được hủy việc' using errcode = '42501';
  end if;
  update public.jobs
  set status = 'cancelled',
      review_note = case
        when length(trim(coalesce(p_note, ''))) > 0 then left(trim(p_note), 1000)
        else review_note
      end,
      updated_at = now()
  where id = job_id and status <> 'approved';
  if not found then
    raise exception 'Không thể hủy việc đã duyệt hoặc không tồn tại' using errcode = '42501';
  end if;
end;
$$;

revoke all on function
  public.submit_job(uuid, text, integer, jsonb),
  public.approve_job(uuid, text, integer),
  public.request_changes(uuid, text, integer),
  public.reassign_job(uuid, uuid),
  public.cancel_job(uuid, text)
from public, anon;

grant execute on function
  public.submit_job(uuid, text, integer, jsonb),
  public.approve_job(uuid, text, integer),
  public.request_changes(uuid, text, integer),
  public.reassign_job(uuid, uuid),
  public.cancel_job(uuid, text)
to authenticated;

commit;
