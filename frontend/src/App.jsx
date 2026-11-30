import { useCallback, useEffect, useRef, useState } from "react";
import ArchitectureWorkspace from "./workspaces/ArchitectureWorkspace";
import AzureConnectionWorkspace from "./workspaces/AzureConnectionWorkspace";
import AzureInventoryWorkspace from "./workspaces/AzureInventoryWorkspace";
import AzureMonitoringWorkspace from "./workspaces/AzureMonitoringWorkspace";
import AzureNetworkWorkspace from "./workspaces/AzureNetworkWorkspace";
import AzureSecurityWorkspace from "./workspaces/AzureSecurityWorkspace";
import AzureActualCostWorkspace from "./workspaces/AzureActualCostWorkspace";
import AzureBackupWorkspace from "./workspaces/AzureBackupWorkspace";
import GitHubPipelineWorkspace from "./workspaces/GitHubPipelineWorkspace";
import ReportsWorkspace from "./workspaces/ReportsWorkspace";
import PlatformDashboard from "./workspaces/PlatformDashboard";
import ComplianceWorkspace from "./workspaces/ComplianceWorkspace";
import AssessmentWorkspace from "./workspaces/AssessmentWorkspace";
import { AccountWorkspace, SignInForm } from "./workspaces/AccountWorkspace";
import { getBuildInfo, getCurrentUser, logout, onUnauthorized, setApiSession } from "./services/api";
import "./styles/app.css";
import "./styles/platform.css";
import "./styles/account.css";
import "./styles/observability.css";
import "./styles/theme.css";

const NAV_SECTIONS = [
  ["Priorities", [["overview", "Overview"]]],
  ["Design and Azure", [["architecture", "Architecture Studio"], ["inventory", "Azure Inventory"], ["azure", "Azure Connection"]]],
  ["Operate and protect", [
    ["monitoring", "Monitoring"], ["network", "Network"], ["security", "Security"], ["compliance", "Compliance"],
    ["assessments", "Assessments"], ["cost", "Cost"], ["devsecops", "DevSecOps"], ["backup", "Backup"],
  ]],
  ["Evidence and reporting", [["reports", "Reports"]]],
];

export default function App() {
  const [user, setUser] = useState(null);
  const [clientId, setClientId] = useState("");
  const [workspace, setWorkspace] = useState(() => {
    const requested = new URLSearchParams(window.location.search).get("workspace");
    return NAV_SECTIONS.some(([, items]) => items.some(([id]) => id === requested)) ? requested : "overview";
  });
  const [checking, setChecking] = useState(true);
  const [signingOut, setSigningOut] = useState(false);
  const [notice, setNotice] = useState("");
  const [build, setBuild] = useState(null);
  const [navOpen, setNavOpen] = useState(false);
  const currentClient = useRef("");
  const sessionVersion = useRef(0);

  const selectClient = useCallback((id) => {
    if (currentClient.current === id) return;
    currentClient.current = id;
    setApiSession(id);
    setClientId(id);
  }, []);

  const endSession = useCallback((message = "") => {
    sessionVersion.current += 1;
    currentClient.current = "";
    setApiSession();
    setClientId("");
    setUser(null);
    setWorkspace("overview");
    setNotice(message);
  }, []);

  const refreshUser = useCallback(async () => {
    const version = sessionVersion.current;
    const account = await getCurrentUser();
    if (version !== sessionVersion.current) return;
    const client = account.memberships.find((item) => item.client_id === currentClient.current) || account.memberships[0];
    selectClient(client?.client_id || "");
    setUser(account);
  }, [selectClient]);

  const checkSession = useCallback(async () => {
    setChecking(true);
    setNotice("");
    try {
      await refreshUser();
    } catch (error) {
      endSession(error.status === 401 ? "" : error.message);
    } finally {
      setChecking(false);
    }
  }, [endSession, refreshUser]);

  useEffect(() => {
    const unsubscribe = onUnauthorized(() => endSession("Your session ended. Sign in again."));
    void checkSession();
    return unsubscribe;
  }, [checkSession, endSession]);

  useEffect(() => {
    getBuildInfo().then(setBuild).catch(() => setBuild({ version: "unknown", build: {} }));
  }, []);

  function openWorkspace(id) {
    setWorkspace(id);
    setNavOpen(false);
  }

  async function signOut() {
    setSigningOut(true);
    setNotice("");
    try {
      await logout();
      endSession();
    } catch (error) {
      if (error.status !== 401) setNotice(error.message);
    } finally {
      setSigningOut(false);
    }
  }

  if (checking) return <main className="account-screen" role="status">Checking your session…</main>;
  if (!user) return <SignInForm notice={notice} onSignIn={async () => {
    await refreshUser();
    setNotice("");
  }} />;

  const activeClient = user.memberships.find((item) => item.client_id === clientId);
  const canEdit = activeClient?.role === "admin" || activeClient?.role === "editor";

  return (
    <div className="app-shell">
      <aside className="app-nav">
        <div className="nav-top">
          <div className="brand">MonitorAI</div>
          <button type="button" className="nav-toggle" aria-expanded={navOpen} aria-controls="workspace-navigation"
            onClick={() => setNavOpen((open) => !open)}>{navOpen ? "Close" : "Menu"}</button>
        </div>
        <nav id="workspace-navigation" className={`nav-list ${navOpen ? "open" : ""}`} aria-label="Workspace navigation">
          {activeClient && NAV_SECTIONS.map(([section, items]) => <div className="nav-group" key={section}>
            <span className="nav-section">{section}</span>
            {items.map(([id, label]) => <button key={id} type="button" className={`nav-item ${workspace === id ? "active" : ""}`}
              aria-current={workspace === id ? "page" : undefined} onClick={() => openWorkspace(id)}>{label}</button>)}
          </div>)}
          <div className="nav-group">
            <button type="button" className={`nav-item ${workspace === "account" ? "active" : ""}`}
              aria-current={workspace === "account" ? "page" : undefined} onClick={() => openWorkspace("account")}>Account</button>
          </div>
        </nav>
        <div className={`session-controls ${navOpen ? "open" : ""}`}>
          {activeClient && <label>
            Client
            <select value={clientId} onChange={(event) => selectClient(event.target.value)}>
              {user.memberships.map((item) => (
                <option key={item.client_id} value={item.client_id}>{item.client_name}</option>
              ))}
            </select>
          </label>}
          {activeClient && <small>Role {activeClient.role}</small>}
          <button onClick={signOut} disabled={signingOut}>Sign out</button>
          <small title={build?.build?.built_at || "Build time unknown"}>
            Version {build?.version || "unknown"} · {build?.build?.commit?.slice(0, 12) || "revision unknown"}
          </small>
        </div>
      </aside>

      <main className="app-main" key={clientId}>
        {notice && <div className="error" role="alert">{notice}</div>}
        {workspace === "account" || !activeClient ? (
          <AccountWorkspace user={user} client={activeClient} onMembershipChange={refreshUser}
            onPasswordChanged={() => endSession("Password changed. Sign in with your new password.")} />
        ) : workspace === "overview" ? (
          <PlatformDashboard clientName={activeClient.client_name} onOpen={setWorkspace} />
        ) : workspace === "azure" ? (
          <AzureConnectionWorkspace canManage={activeClient.role === "admin"} />
        ) : workspace === "inventory" ? (
          <AzureInventoryWorkspace canRefresh={canEdit} />
        ) : workspace === "monitoring" ? (
          <AzureMonitoringWorkspace canRefresh={canEdit} canManageSchedule={activeClient.role === "admin"} />
        ) : workspace === "network" ? (
          <AzureNetworkWorkspace canRefresh={canEdit} />
        ) : workspace === "security" ? (
          <AzureSecurityWorkspace canRefresh={canEdit} />
        ) : workspace === "compliance" ? (
          <ComplianceWorkspace canEdit={canEdit} />
        ) : workspace === "cost" ? (
          <AzureActualCostWorkspace canEdit={canEdit} />
        ) : workspace === "backup" ? (
          <AzureBackupWorkspace canEdit={canEdit} />
        ) : workspace === "devsecops" ? (
          <GitHubPipelineWorkspace canEdit={canEdit} canManageConnection={activeClient.role === "admin"} />
        ) : workspace === "reports" ? (
          <ReportsWorkspace />
        ) : workspace === "assessments" ? (
          <AssessmentWorkspace canEdit={canEdit} canManageRisk={activeClient.role === "admin"} />
        ) : (
          <ArchitectureWorkspace canEdit={canEdit} canApprove={activeClient.role === "admin"} />
        )}
      </main>
    </div>
  );
}
