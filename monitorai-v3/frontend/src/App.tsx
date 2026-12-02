import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { areas } from "./navigation";
import type { Membership } from "./identity";
import { MembershipAudit, type ReadMembershipAudit } from "./MembershipAudit";
import type { TenantRequest } from "./CloudWorkspace";
import { ApplicationSettingsPage, ManageUsers } from "./WorkspaceAdministration";

const Dashboard = lazy(() => import("./Dashboard"));

function Workspace({ area, title, description }: { area: string; title: string; description: string }) {
  return (
    <>
      <h1>{title}</h1>
      <p className="intro">{description}</p>
      <section className="empty-panel" aria-label={`${title} status`}>
        <h2>No {title.toLowerCase()} records</h2>
        <p>{area} data will appear when this module is enabled.</p>
        <Link to="/">Return to Dashboard</Link>
      </section>
    </>
  );
}

function WorkspaceAccess({ membership, request }: { membership: Membership; request?: TenantRequest }) {
  return (
    <>
      <h1>Users &amp; Roles</h1>
      <p className="intro">{membership.tenant_name}</p>
      <section className="card" aria-labelledby="your-access">
        <h2 id="your-access">Your access</h2>
        <p>Role: {membership.role}</p>
        <ul>{membership.permissions.map((permission) => <li key={permission}>{permission}</li>)}</ul>
      </section>
      {membership.permissions.includes("memberships.manage") && request && <ManageUsers request={request} />}
    </>
  );
}

class WorkspaceErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() { return { failed: true }; }

  render() {
    return this.state.failed
      ? <><h1>Workspace unavailable</h1><p role="alert">Reload the page or return to Dashboard.</p><Link to="/">Dashboard</Link></>
      : this.props.children;
  }
}

export function App({ membership, accountControls, readAudit, tenantRequest }: {
  membership?: Membership;
  accountControls?: ReactNode;
  readAudit?: ReadMembershipAudit;
  tenantRequest?: TenantRequest;
}) {
  const location = useLocation();
  const activeArea = location.pathname.split("/")[1];
  const currentArea = areas.find((area) => area.slug === activeArea);
  const [openArea, setOpenArea] = useState(activeArea);
  const content = useRef<HTMLElement>(null);
  const previousPath = useRef(location.pathname);

  useEffect(() => {
    setOpenArea(activeArea);
    if (previousPath.current !== location.pathname) {
      previousPath.current = location.pathname;
      content.current?.focus();
    }
  }, [activeArea, location.pathname]);

  return (
    <div className="app">
      <a className="skip-link" href="#workspace" onClick={(event) => {
        event.preventDefault();
        content.current?.focus();
      }}>Skip to content</a>
      <header className="header">
        <Link to="/" className="brand">MonitorAI <span>V3</span></Link>
        <div className="account-controls">{accountControls ?? <span className="environment">Development</span>}</div>
      </header>
      <aside className="sidebar">
        <nav aria-label="Main navigation">
          <ul>
            {areas.map((area) => (
              <li key={area.slug}>
                {area.sections.length === 0 ? (
                  <NavLink to="/" end>{area.label}</NavLink>
                ) : (
                  <>
                    <button className="section-toggle" type="button"
                      aria-expanded={openArea === area.slug}
                      aria-controls={`nav-${area.slug}`}
                      onClick={() => setOpenArea(openArea === area.slug ? "" : area.slug)}>
                      {area.label}
                      <span className="chevron" aria-hidden="true" />
                    </button>
                    <ul className="subnav" id={`nav-${area.slug}`} hidden={openArea !== area.slug}>
                      {area.sections.map(([slug, label]) => (
                        <li key={slug}><NavLink to={`/${area.slug}/${slug}`}>{label}</NavLink></li>
                      ))}
                    </ul>
                  </>
                )}
              </li>
            ))}
          </ul>
        </nav>
      </aside>
      <main id="workspace" tabIndex={-1} ref={content}>
        {currentArea?.slug && <nav className="breadcrumb" aria-label="Breadcrumb">
          <Link to="/">Dashboard</Link> <span aria-hidden="true">/</span> <span>{currentArea.label}</span>
        </nav>}
        <WorkspaceErrorBoundary key={location.pathname}>
        <Suspense fallback={<p role="status">Loading workspace</p>}>
          <Routes>
            <Route path="/" element={<Dashboard />} />
            {areas.flatMap((area) => area.sections.map(([slug, label]) => {
              let page = <Workspace title={label} area={area.label} description={area.description} />;
              if (membership && area.slug === "settings") {
                if (slug === "access") page = <WorkspaceAccess membership={membership} request={tenantRequest} />;
                if (slug === "application" && tenantRequest) {
                  page = <ApplicationSettingsPage request={tenantRequest} canEdit={membership.permissions.includes("settings.manage")} />;
                }
                if (slug === "audit") {
                  page = membership.permissions.includes("audit.read") && readAudit
                    ? <MembershipAudit read={readAudit} />
                    : <><h1>Audit History</h1><p>Your workspace role does not grant access to audit history.</p></>;
                }
              }
              if (membership && !membership.permissions.includes("tenant.read")) {
                page = <><h1>{label}</h1><p role="alert">Your workspace role does not grant access.</p></>;
              }
              return <Route key={`${area.slug}/${slug}`} path={`/${area.slug}/${slug}`} element={page} />;
            }))}
            <Route path="*" element={<><h1>Page unavailable</h1><Link to="/">Go to Dashboard</Link></>} />
          </Routes>
        </Suspense>
        </WorkspaceErrorBoundary>
      </main>
    </div>
  );
}
