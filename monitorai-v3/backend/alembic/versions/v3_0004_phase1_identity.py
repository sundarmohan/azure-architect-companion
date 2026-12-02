"""Add local accounts, revocable sessions and tenant settings."""

from alembic import op

revision = "v3_0004"
down_revision = "v3_0003"
branch_labels = None
depends_on = None

CONTEXT = "nullif(current_setting('app.tenant_id', true), '')::uuid"


def upgrade():
    op.execute("""
        CREATE TABLE public.role (key text PRIMARY KEY)
    """)
    op.execute("""
        INSERT INTO public.role VALUES ('administrator'), ('operator'), ('viewer')
    """)
    op.execute("""
        CREATE TABLE public.permission (key text PRIMARY KEY)
    """)
    op.execute("""
        INSERT INTO public.permission VALUES
          ('tenant.read'), ('operations.manage'), ('inventory.sync'), ('memberships.manage'),
          ('audit.read'), ('connections.manage'), ('settings.manage')
    """)
    op.execute("""
        CREATE TABLE public.role_permission (
          role_key text REFERENCES public.role(key), permission_key text REFERENCES public.permission(key),
          PRIMARY KEY (role_key, permission_key)
        )
    """)
    op.execute("INSERT INTO public.role_permission SELECT 'administrator', key FROM public.permission")
    op.execute("""
        INSERT INTO public.role_permission VALUES
          ('viewer', 'tenant.read'), ('operator', 'tenant.read'),
          ('operator', 'operations.manage'), ('operator', 'inventory.sync')
    """)
    op.execute("""
        ALTER TABLE public.membership ADD CONSTRAINT membership_role_fkey
        FOREIGN KEY (role_key) REFERENCES public.role(key)
    """)
    op.execute("GRANT SELECT ON public.role_permission TO monitorai_v3_web")
    op.execute("""
        CREATE TABLE public.local_account (
          principal_id uuid PRIMARY KEY REFERENCES public.principal(id),
          tenant_id uuid NOT NULL,
          username text NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9][a-z0-9._@+-]{2,119}$'),
          password_hash text NOT NULL CHECK (length(password_hash) BETWEEN 1 AND 512),
          FOREIGN KEY (tenant_id, principal_id) REFERENCES public.membership(tenant_id, principal_id)
        )
    """)
    op.execute("""
        CREATE TABLE public.local_session (
          token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash) = 32),
          principal_id uuid NOT NULL REFERENCES public.local_account(principal_id),
          expires_at timestamptz NOT NULL
        )
    """)
    op.execute("CREATE INDEX local_session_expiry_idx ON public.local_session (expires_at)")
    op.execute("CREATE INDEX local_account_tenant_idx ON public.local_account (tenant_id, principal_id)")
    op.execute("""
        CREATE TABLE public.application_settings (
          tenant_id uuid PRIMARY KEY REFERENCES public.tenant(id),
          display_name text NOT NULL CHECK (length(btrim(display_name)) BETWEEN 1 AND 120),
          timezone text NOT NULL CHECK (length(timezone) BETWEEN 1 AND 128)
        )
    """)
    for table in ("local_account", "application_settings"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_scope ON public.{table} TO monitorai_v3_web
            USING (tenant_id = {CONTEXT}) WITH CHECK (tenant_id = {CONTEXT})
        """)
    op.execute("""
        CREATE POLICY local_auth_owner ON public.local_account TO CURRENT_USER
        USING (true) WITH CHECK (true)
    """)
    op.execute("GRANT SELECT (principal_id, tenant_id, username) ON public.local_account TO monitorai_v3_web")
    op.execute("GRANT SELECT ON public.membership TO monitorai_v3_web")
    op.execute("GRANT SELECT, INSERT, UPDATE ON public.application_settings TO monitorai_v3_web")
    op.execute("""
        CREATE FUNCTION public.v3_local_credentials(account_name text)
        RETURNS TABLE (principal_id uuid, password_hash text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$
            SELECT a.principal_id, a.password_hash FROM public.local_account AS a WHERE a.username = account_name
        $fn$
    """)
    op.execute("""
        CREATE FUNCTION public.v3_local_session_create(session_hash bytea, subject_id uuid)
        RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$
        BEGIN
            DELETE FROM public.local_session WHERE expires_at <= now();
            INSERT INTO public.local_session(token_hash, principal_id, expires_at)
            VALUES (session_hash, subject_id, now() + interval '8 hours');
        END;
        $fn$
    """)
    op.execute("""
        CREATE FUNCTION public.v3_local_session_read(session_hash bytea)
        RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$
            SELECT principal_id FROM public.local_session
            WHERE token_hash = session_hash AND expires_at > now()
        $fn$
    """)
    op.execute("""
        CREATE FUNCTION public.v3_local_session_delete(session_hash bytea)
        RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$ DELETE FROM public.local_session WHERE token_hash = session_hash $fn$
    """)
    op.execute(f"""
        CREATE FUNCTION public.v3_local_user_create(account_id uuid, account_name text, digest text, assigned_role text)
        RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$
        DECLARE workspace uuid := {CONTEXT};
        BEGIN
            INSERT INTO public.principal(id, issuer, subject) VALUES (account_id, 'local', account_id::text);
            INSERT INTO public.membership(tenant_id, principal_id, role_key) VALUES (workspace, account_id, assigned_role);
            INSERT INTO public.local_account(principal_id, tenant_id, username, password_hash)
            VALUES (account_id, workspace, account_name, digest);
            RETURN true;
        EXCEPTION WHEN unique_violation THEN
            RETURN false;
        END;
        $fn$
    """)
    op.execute(f"""
        CREATE FUNCTION public.v3_local_user_role(account_id uuid, assigned_role text)
        RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $fn$
        DECLARE workspace uuid := {CONTEXT};
        DECLARE previous_role text;
        BEGIN
            PERFORM 1 FROM public.tenant WHERE id = workspace FOR UPDATE;
            SELECT m.role_key INTO previous_role
            FROM public.local_account AS a JOIN public.membership AS m
                ON a.tenant_id = m.tenant_id AND a.principal_id = m.principal_id
            WHERE a.tenant_id = workspace AND a.principal_id = account_id;
            IF previous_role IS NULL THEN
               RETURN 'missing';
            END IF;
            IF previous_role = 'administrator' AND assigned_role <> 'administrator'
              AND NOT EXISTS (
                SELECT 1 FROM public.membership AS m
                WHERE m.tenant_id = workspace AND m.principal_id <> account_id AND m.role_key = 'administrator'
              ) THEN
               RETURN 'last_administrator';
            END IF;
            UPDATE public.membership SET role_key = assigned_role
            WHERE tenant_id = workspace AND principal_id = account_id;
            RETURN 'updated';
        END;
        $fn$
    """)
    for function in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION public.{function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION public.{function} TO monitorai_v3_web")


FUNCTIONS = (
    "v3_local_credentials(text)",
    "v3_local_session_create(bytea, uuid)",
    "v3_local_session_read(bytea)",
    "v3_local_session_delete(bytea)",
    "v3_local_user_create(uuid, text, text, text)",
    "v3_local_user_role(uuid, text)",
)


def downgrade():
    for function in reversed(FUNCTIONS):
        op.execute(f"DROP FUNCTION public.{function}")
    op.execute("REVOKE SELECT ON public.membership FROM monitorai_v3_web")
    for table in ("application_settings", "local_session", "local_account"):
        op.drop_table(table, schema="public")
    op.execute("ALTER TABLE public.membership DROP CONSTRAINT membership_role_fkey")
    for table in ("role_permission", "permission", "role"):
        op.drop_table(table, schema="public")
