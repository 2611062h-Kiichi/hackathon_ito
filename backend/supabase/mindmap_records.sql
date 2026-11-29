-- ことばマップの記録（AI解説の要約・次の一歩・マップの図）
-- Supabase の SQL Editor に貼り付けて実行する（何度実行しても壊れないようにしてある）

create table if not exists public.mindmap_records (
  id            uuid primary key default gen_random_uuid(),
  user_id       text not null,                 -- 端末ID（ブラウザで発行）
  root_word     text not null,                 -- 知りたかった言葉
  summary       text not null,                 -- AI解説の要約
  next_step     text not null,                 -- 次の一歩
  known_count   integer not null default 0,    -- ○ の見出しの数
  unknown_count integer not null default 0,    -- × の見出しの数
  map           jsonb not null,                -- マップの図（言葉・位置・○×・つながり）
  created_at    timestamptz not null default now()
);

create index if not exists mindmap_records_user_created_idx
  on public.mindmap_records (user_id, created_at desc);

-- 画面から直接DBを読み書きさせない（必ずバックエンド経由にする）
alter table public.mindmap_records enable row level security;
revoke all on public.mindmap_records from anon, authenticated;
grant select, insert, update, delete on public.mindmap_records to service_role;
