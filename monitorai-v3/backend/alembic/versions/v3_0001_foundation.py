"""Create V3 identity storage, tenant boundaries, and durable job primitives."""

from alembic import op

revision = "v3_0001"
down_revision = None
branch_labels = None
depends_on = None

TENANT_TABLES = ("membership", "job", "job_event", "outbox_event")
TENANT_CONTEXT = "nullif(current_setting('app.tenant_id', true), '')::uuid"


def upgrade():
    op.execute("""
        CREATE TABLE public.tenant (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            slug text NOT NULL UNIQUE,
            name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE public.principal (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            issuer text NOT NULL,
            subject text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (issuer, subject)
        )
    """)
    op.execute("""
        CREATE TABLE public.membership (
            tenant_id uuid NOT NULL REFERENCES public.tenant(id),
            principal_id uuid NOT NULL REFERENCES public.principal(id),
            role_key text NOT NULL CHECK (role_key IN ('administrator', 'operator', 'viewer')),
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (tenant_id, principal_id)
        )
    """)
    op.execute("""
        CREATE TABLE public.job (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES public.tenant(id),
            job_type text NOT NULL CHECK (length(job_type) BETWEEN 1 AND 128),
            payload jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(payload) = 'object'),
            idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 1 AND 128),
            state text NOT NULL DEFAULT 'queued'
                CHECK (state IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')),
            attempt integer NOT NULL DEFAULT 0 CHECK (attempt >= 0),
            max_attempts integer NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 10),
            run_after timestamptz NOT NULL DEFAULT now(),
            execution_deadline timestamptz NOT NULL DEFAULT (now() + interval '1 hour'),
            lease_owner text,
            lease_until timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, job_type, idempotency_key),
            CHECK ((state = 'running') = (lease_owner IS NOT NULL AND lease_until IS NOT NULL)),
            CHECK ((lease_owner IS NULL) = (lease_until IS NULL))
        )
    """)
    op.execute("""
        CREATE INDEX job_claim_idx ON public.job (run_after, created_at, id)
        WHERE state IN ('queued', 'running')
    """)
    op.execute("""
        CREATE TABLE public.job_event (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL,
            job_id uuid NOT NULL,
            event_type text NOT NULL,
            details jsonb NOT NULL DEFAULT '{}',
            error_category text,
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id, job_id) REFERENCES public.job(tenant_id, id)
        )
    """)
    op.execute("""
        CREATE TABLE public.outbox_event (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES public.tenant(id),
            event_type text NOT NULL,
            payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            created_at timestamptz NOT NULL DEFAULT now(),
            delivered_at timestamptz
        )
    """)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_scope ON public.{table} TO monitorai_v3_web, monitorai_v3_worker
            USING (tenant_id = {TENANT_CONTEXT})
            WITH CHECK (tenant_id = {TENANT_CONTEXT})
        """)

    # The function owner has narrow policies on scheduler tables so the worker
    # can claim across tenants only through the fixed function below.
    op.execute("""
        CREATE POLICY claim_scheduler ON public.job TO CURRENT_USER
        USING (true) WITH CHECK (true)
    """)
    op.execute("""
        CREATE POLICY write_scheduler_events ON public.job_event FOR INSERT TO CURRENT_USER
        WITH CHECK (true)
    """)
    op.execute("""
        CREATE FUNCTION public.claim_v3_job(worker_id text, lease_seconds integer)
        RETURNS TABLE (
            id uuid, tenant_id uuid, job_type text, payload jsonb, attempt integer,
            execution_deadline timestamptz
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $$
        BEGIN
            IF worker_id IS NULL OR length(worker_id) NOT BETWEEN 1 AND 255
                OR lease_seconds IS NULL OR lease_seconds NOT BETWEEN 1 AND 300 THEN
                RAISE EXCEPTION 'Invalid V3 job lease parameters';
            END IF;

            WITH expired AS (
                SELECT j.id FROM public.job AS j
                WHERE (j.state = 'queued' OR (j.state = 'running' AND j.lease_until <= now()))
                  AND (j.execution_deadline <= now() OR j.attempt >= j.max_attempts)
                ORDER BY j.run_after, j.created_at, j.id
                LIMIT 100
                FOR UPDATE SKIP LOCKED
            ),
            terminal AS (
                UPDATE public.job AS j
                SET state = 'failed', lease_owner = NULL, lease_until = NULL
                FROM expired WHERE j.id = expired.id
                RETURNING j.id, j.tenant_id
            )
            INSERT INTO public.job_event (job_id, tenant_id, event_type, error_category)
            SELECT t.id, t.tenant_id, 'failed', 'job.deadline_or_attempts_exhausted' FROM terminal AS t;

            RETURN QUERY
            WITH candidate AS (
                SELECT j.id FROM public.job AS j
                WHERE (j.state = 'queued' OR (j.state = 'running' AND j.lease_until <= now()))
                  AND j.run_after <= now()
                  AND j.execution_deadline > now()
                  AND j.attempt < j.max_attempts
                ORDER BY j.run_after, j.created_at, j.id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            ),
            claimed AS (
                UPDATE public.job AS j
                SET state = 'running', lease_owner = worker_id, attempt = j.attempt + 1,
                    lease_until = least(j.execution_deadline, now() + make_interval(secs => lease_seconds))
                FROM candidate WHERE j.id = candidate.id
                RETURNING j.id, j.tenant_id, j.job_type, j.payload, j.attempt, j.execution_deadline
            ),
            events AS (
                INSERT INTO public.job_event (job_id, tenant_id, event_type)
                SELECT c.id, c.tenant_id, 'claimed' FROM claimed AS c
            )
            SELECT c.id, c.tenant_id, c.job_type, c.payload, c.attempt, c.execution_deadline
            FROM claimed AS c;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.claim_v3_job(text, integer) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.claim_v3_job(text, integer) TO monitorai_v3_worker")
    op.execute("GRANT USAGE ON SCHEMA public TO monitorai_v3_web, monitorai_v3_worker")
    op.execute("GRANT SELECT ON public.alembic_version TO monitorai_v3_web")
    op.execute("GRANT SELECT, INSERT ON public.job, public.outbox_event TO monitorai_v3_web")
    op.execute("GRANT SELECT ON public.job_event TO monitorai_v3_web")
    op.execute("GRANT SELECT ON public.job TO monitorai_v3_worker")
    op.execute("GRANT UPDATE (state, lease_owner, lease_until) ON public.job TO monitorai_v3_worker")
    op.execute("GRANT INSERT ON public.job_event TO monitorai_v3_worker")


def downgrade():
    op.execute("DROP FUNCTION public.claim_v3_job(text, integer)")
    for table in ("outbox_event", "job_event", "job", "membership", "principal", "tenant"):
        op.drop_table(table, schema="public")
