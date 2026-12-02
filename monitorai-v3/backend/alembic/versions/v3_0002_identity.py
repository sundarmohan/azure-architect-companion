"""Authorize Entra principals and record membership changes."""

from alembic import op

revision = "v3_0002"
down_revision = "v3_0001"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE POLICY provision_memberships ON public.membership TO CURRENT_USER
        USING (true) WITH CHECK (true)
    """)
    op.execute("CREATE INDEX membership_principal_idx ON public.membership (principal_id, tenant_id)")
    op.execute("""
        CREATE FUNCTION public.v3_identity_memberships(identity_issuer text, identity_subject text)
        RETURNS TABLE (tenant_id uuid, tenant_slug text, tenant_name text, role text)
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $$
            SELECT t.id, t.slug, t.name, m.role_key
            FROM public.principal AS p
            JOIN public.membership AS m ON m.principal_id = p.id
            JOIN public.tenant AS t ON t.id = m.tenant_id
            WHERE p.issuer = identity_issuer AND p.subject = identity_subject
            ORDER BY t.slug
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.v3_identity_memberships(text, text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.v3_identity_memberships(text, text) TO monitorai_v3_web")

    op.execute("""
        CREATE TABLE public.membership_audit (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL,
            principal_id uuid NOT NULL,
            actor_role text NOT NULL,
            previous_role text,
            assigned_role text,
            occurred_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE INDEX membership_audit_recent_idx
        ON public.membership_audit (tenant_id, occurred_at DESC, id DESC)
    """)
    op.execute("ALTER TABLE public.membership_audit ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.membership_audit FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY write_membership_audit ON public.membership_audit
        FOR INSERT TO CURRENT_USER WITH CHECK (true)
    """)
    op.execute("""
        CREATE POLICY read_membership_audit ON public.membership_audit
        FOR SELECT TO monitorai_v3_web
        USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
    """)
    op.execute("GRANT SELECT ON public.membership_audit TO monitorai_v3_web")
    op.execute("""
        CREATE FUNCTION public.v3_record_membership_change()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, pg_temp
        AS $$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                IF NEW.tenant_id <> OLD.tenant_id OR NEW.principal_id <> OLD.principal_id THEN
                    RAISE EXCEPTION 'Reassign memberships by revoking and provisioning separately';
                END IF;
                IF NEW.role_key = OLD.role_key THEN
                    RETURN NEW;
                END IF;
            END IF;
            INSERT INTO public.membership_audit
                (tenant_id, principal_id, actor_role, previous_role, assigned_role)
            VALUES (
                CASE WHEN TG_OP = 'DELETE' THEN OLD.tenant_id ELSE NEW.tenant_id END,
                CASE WHEN TG_OP = 'DELETE' THEN OLD.principal_id ELSE NEW.principal_id END,
                current_user,
                CASE WHEN TG_OP <> 'INSERT' THEN OLD.role_key END,
                CASE WHEN TG_OP <> 'DELETE' THEN NEW.role_key END
            );
            RETURN NULL;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.v3_record_membership_change() FROM PUBLIC")
    op.execute("""
        CREATE TRIGGER membership_audit_event
        AFTER INSERT OR UPDATE OR DELETE ON public.membership
        FOR EACH ROW EXECUTE FUNCTION public.v3_record_membership_change()
    """)


def downgrade():
    op.execute("DROP TRIGGER membership_audit_event ON public.membership")
    op.execute("DROP FUNCTION public.v3_record_membership_change()")
    op.drop_table("membership_audit", schema="public")
    op.execute("DROP FUNCTION public.v3_identity_memberships(text, text)")
    op.execute("DROP INDEX public.membership_principal_idx")
    op.execute("DROP POLICY provision_memberships ON public.membership")
