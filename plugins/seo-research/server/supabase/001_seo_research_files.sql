-- SEO-002: the seo-research store in the research-pipeline Supabase project (xoiazflgpfeuxmwhmsbv).
-- Applied with the Supabase connector as migrations seo_research_files and seo_research_rpc on 2026-12-14,
-- then seo_research_write_cas; this file is the readback of what the database holds after all three.

create table if not exists public.seo_research_files (
  path text primary key,
  body jsonb not null,
  written_at timestamptz not null default now()
);
alter table public.seo_research_files enable row level security;
revoke all on public.seo_research_files from anon, authenticated;

create schema if not exists seo_research_private;
revoke all on schema seo_research_private from public, anon, authenticated;
-- One row: the SHA-256 (lowercase hex) of the token in the connector URL and the vault's seo-research.env.
create table if not exists seo_research_private.config (id int primary key default 1 check (id = 1), token_sha256 text not null);
create extension if not exists pgcrypto with schema extensions;

create or replace function public.seo_research_token_ok(p_token text) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from seo_research_private.config c
                 where p_token is not null and c.token_sha256 = encode(extensions.digest(p_token, 'sha256'), 'hex'));
$$;

-- Every row, ordered by path; PostgREST pages it by the Range header. A wrong token raises 42501.
create or replace function public.seo_research_read(p_token text)
returns table (path text, body jsonb)
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.seo_research_token_ok(p_token) then raise exception 'forbidden' using errcode = '42501'; end if;
  return query select f.path, f.body from public.seo_research_files f order by f.path;
end $$;

-- p_mode 'insert': write only if p_path is new. p_mode 'cas': write only if the row still holds p_expect
-- (null: the row must not exist). Returns true when it wrote. A wrong token raises 42501.
drop function if exists public.seo_research_write(text, text, jsonb, boolean);
create or replace function public.seo_research_write(p_token text, p_path text, p_body jsonb, p_mode text, p_expect jsonb)
returns boolean
language plpgsql volatile security definer set search_path = '' as $$
declare n int;
begin
  if not public.seo_research_token_ok(p_token) then raise exception 'forbidden' using errcode = '42501'; end if;
  if p_mode = 'insert' or (p_mode = 'cas' and p_expect is null) then
    insert into public.seo_research_files (path, body) values (p_path, p_body) on conflict (path) do nothing;
    get diagnostics n = row_count;
    return n = 1;
  elsif p_mode = 'cas' then
    update public.seo_research_files set body = p_body, written_at = now() where path = p_path and body = p_expect;
    get diagnostics n = row_count;
    return n = 1;
  end if;
  raise exception 'p_mode must be insert or cas' using errcode = '22023';
end $$;

revoke all on function public.seo_research_token_ok(text) from public, anon, authenticated;
revoke all on function public.seo_research_read(text) from public;
revoke all on function public.seo_research_write(text, text, jsonb, text, jsonb) from public;
grant execute on function public.seo_research_read(text) to anon;
grant execute on function public.seo_research_write(text, text, jsonb, text, jsonb) to anon;
