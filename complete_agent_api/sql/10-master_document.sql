create table public.master_documents (
  id uuid not null default gen_random_uuid (),
  source_entity_id text not null,
  created_at timestamp with time zone null,
  raw_data jsonb null,
  synced_at timestamp with time zone null default now(),
  source_event_tbl_id uuid not null,
  is_deleted boolean null default false,
  vectorized boolean null,
  constraint master_documents_pkey primary key (id),
  constraint master_documents_clio_entity_id_key unique (source_entity_id)
) TABLESPACE pg_default;

create index IF not exists idx_documents_external_id on public.master_documents using btree (source_entity_id) TABLESPACE pg_default;

create index IF not exists idx_documents_synced_at on public.master_documents using btree (synced_at) TABLESPACE pg_default;