import { lazy, Suspense, useEffect, useState } from "react";
import { loadIdentityConfig, type EntraConfig } from "./identity";
import { LocalIdentity } from "./LocalIdentity";

const EntraSignIn = lazy(() => import("./EntraSignIn"));

export function IdentityGate() {
  const [config, setConfig] = useState<{ entra: EntraConfig | null; local: boolean }>();
  const [failed, setFailed] = useState(false);
  const [useEntra, setUseEntra] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      setFailed(true);
      controller.abort();
    }, 5000);
    void loadIdentityConfig(controller.signal).then((result) => {
      if (!controller.signal.aborted) setConfig(result);
    }).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    }).finally(() => window.clearTimeout(timeout));
    return () => {
      controller.abort();
      window.clearTimeout(timeout);
    };
  }, []);

  if (failed) return <main><h1>MonitorAI V3</h1><p role="alert">Identity service unavailable. Reload to try again.</p></main>;
  if (config === undefined) return <main><p role="status">Checking sign-in configuration</p></main>;
  if (config.local && (!useEntra || !config.entra)) {
    return <LocalIdentity switchToEntra={config.entra ? () => setUseEntra(true) : undefined} />;
  }
  if (!config.entra) return <main className="identity-screen"><section className="card">
    <h1>MonitorAI</h1><p role="alert">Sign-in is unavailable. Contact your administrator.</p>
  </section></main>;
  return (
    <Suspense fallback={<main><p role="status">Loading sign-in</p></main>}>
      <EntraSignIn config={config.entra} switchToLocal={config.local ? () => setUseEntra(false) : undefined} />
    </Suspense>
  );
}
