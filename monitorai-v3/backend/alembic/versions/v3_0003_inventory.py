"""Add tenant-scoped cloud connections and canonical resource inventory."""

from alembic import op

revision = "v3_0003"
down_revision = "v3_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE public.cloud_connection (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES public.tenant(id),
            name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 80),
            provider text NOT NULL DEFAULT 'azure' CHECK (provider = 'azure'),
            subscription_id uuid NOT NULL,
            azure_tenant_id uuid NOT NULL,
            client_id uuid NOT NULL,
            status text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'verified', 'error')),
            last_success_at timestamptz,
            last_attempt_at timestamptz,
            last_error text,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, id),
            UNIQUE (tenant_id, provider, subscription_id)
        )
    """)
    op.execute("""
        CREATE TABLE public.inventory_resource (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL,
            connection_id uuid NOT NULL,
            native_id text NOT NULL CHECK (octet_length(native_id) BETWEEN 1 AND 1600),
            native_key text NOT NULL CHECK (octet_length(native_key) BETWEEN 1 AND 1600),
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 512),
            resource_type text NOT NULL CHECK (length(resource_type) BETWEEN 1 AND 256),
            region text NOT NULL CHECK (length(region) BETWEEN 1 AND 128),
            last_seen_at timestamptz NOT NULL,
            last_seen_job uuid NOT NULL,
            FOREIGN KEY (tenant_id, connection_id)
                REFERENCES public.cloud_connection (tenant_id, id),
            UNIQUE (tenant_id, connection_id, native_key)
        )
    """)
    op.execute("""
        CREATE INDEX inventory_resource_page_idx
        ON public.inventory_resource (tenant_id, connection_id, id)
    """)
    op.execute("""
        CREATE UNIQUE INDEX inventory_active_job_idx
        ON public.job (tenant_id, (payload->>'connection_id'))
        WHERE job_type = 'inventory.azure.sync' AND state IN ('queued', 'running')
    """)
    op.execute("""
        CREATE INDEX inventory_job_event_error_idx ON public.job_event (tenant_id, job_id, created_at DESC, id DESC)
        WHERE error_category IS NOT NULL
    """)
    for table in ("cloud_connection", "inventory_resource"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_scope ON public.{table} TO monitorai_v3_web, monitorai_v3_worker
            USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
        """)
    op.execute("GRANT SELECT ON public.cloud_connection, public.inventory_resource TO monitorai_v3_web")
    op.execute("""
        GRANT INSERT (tenant_id, name, subscription_id, azure_tenant_id, client_id)
        ON public.cloud_connection TO monitorai_v3_web
    """)
    op.execute("GRANT SELECT ON public.cloud_connection, public.inventory_resource TO monitorai_v3_worker")
    op.execute("""
        GRANT UPDATE (status, last_success_at, last_attempt_at, last_error)
        ON public.cloud_connection TO monitorai_v3_worker
    """)
    op.execute("GRANT INSERT, DELETE ON public.inventory_resource TO monitorai_v3_worker")
    op.execute("""
        GRANT UPDATE (native_id, name, resource_type, region, last_seen_at, last_seen_job)
        ON public.inventory_resource TO monitorai_v3_worker
    """)


def downgrade():
    op.execute("DROP INDEX public.inventory_job_event_error_idx")
    op.execute("DROP INDEX public.inventory_active_job_idx")
    op.drop_table("inventory_resource", schema="public")
    op.drop_table("cloud_connection", schema="public")
