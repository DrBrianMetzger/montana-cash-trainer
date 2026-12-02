-- Run through mct_staging with a separately authorized staging connection.
-- Scope is HandLogger only. Other remote MCT tables require reviewed migrations.
\set ON_ERROR_STOP on
BEGIN;

SELECT set_config('mct.deployment', :'deployment', true),
       set_config('mct.staging_ref', :'staging_ref', true),
       set_config('mct.protected_ref', :'protected_ref', true);

DO $$
DECLARE
    staging_ref text := current_setting('mct.staging_ref', true);
    protected_ref text := current_setting('mct.protected_ref', true);
BEGIN
    IF current_setting('mct.deployment', true) IS DISTINCT FROM 'staging'
       OR staging_ref IS NULL OR staging_ref !~ '^[a-z0-9]{20}$'
       OR protected_ref IS NULL OR protected_ref !~ '^[a-z0-9]{20}$'
       OR staging_ref = protected_ref THEN
        RAISE EXCEPTION 'MCT migration requires distinct, approved staging and protected project references';
    END IF;
    IF to_regclass('public.mct_handlogger_state') IS NOT NULL THEN
        RAISE EXCEPTION 'Snapshot table already exists; inspect schema before applying migration';
    END IF;
END $$;

CREATE TABLE public.mct_handlogger_state (
    id text PRIMARY KEY CHECK (id = 'primary'),
    version bigint NOT NULL DEFAULT 1 CHECK (version > 0),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.mct_handlogger_state ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.mct_handlogger_state FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON public.mct_handlogger_state TO service_role;

CREATE FUNCTION public.mct_staging_snapshot_updated_at()
RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    new.updated_at := now();
    RETURN new;
END $$;

CREATE TRIGGER mct_staging_snapshot_updated_at
BEFORE UPDATE ON public.mct_handlogger_state FOR EACH ROW
EXECUTE FUNCTION public.mct_staging_snapshot_updated_at();

COMMIT;
