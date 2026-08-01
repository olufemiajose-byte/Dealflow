-- Knowledge layer retrieval. pgvector where available (Supabase), with a jsonb
-- fallback so the schema applies on any Postgres. Full-text search is always
-- present and is the retrieval floor; vector similarity layers on top when an
-- embedding provider is configured.

do $$
begin
  if exists (select 1 from pg_available_extensions where name = 'vector') then
    create extension if not exists vector;
    execute 'alter table knowledge_items add column if not exists embedding vector(1024)';
  else
    execute 'alter table knowledge_items add column if not exists embedding jsonb';
  end if;
end $$;

alter table knowledge_items
  add column if not exists content_tsv tsvector
  generated always as (to_tsvector('english', content)) stored;

create index if not exists idx_knowledge_tsv on knowledge_items using gin(content_tsv);
