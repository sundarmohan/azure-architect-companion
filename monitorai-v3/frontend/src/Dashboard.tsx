import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { checkReadiness, type Readiness } from "./readiness";
import { areas } from "./navigation";

const labels: Record<Readiness, string> = {
  checking: "Checking",
  ready: "Ready",
  notReady: "Not ready",
  unavailable: "Unavailable",
};

export default function Dashboard() {
  const [readiness, setReadiness] = useState<Readiness>("checking");
  const [check, setCheck] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 5000);
    let active = true;
    void checkReadiness(controller.signal).then((result) => {
      if (active) setReadiness(result);
      window.clearTimeout(timeout);
    });
    return () => {
      active = false;
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [check]);

  return (
    <>
      <h1>Dashboard</h1>
      <p className="intro">Executive overview</p>
      <div className="cards">
        <section className="card" aria-labelledby="api-status">
          <h2 id="api-status">Platform API</h2>
          <p className="state" data-state={readiness} role="status">{labels[readiness]}</p>
          <button type="button" disabled={readiness === "checking"} onClick={() => {
            setReadiness("checking");
            setCheck((previous) => previous + 1);
          }}>Check again</button>
        </section>
      </div>
      <section className="module-overview" aria-labelledby="module-heading">
        <h2 id="module-heading">Modules</h2>
        <ul className="cards module-list">
          {areas.filter((area) => area.sections.length).map((area) => (
            <li key={area.slug} className="card">
              <h3><Link to={`/${area.slug}/${area.sections[0][0]}`}>{area.label}</Link></h3>
              <p>{area.description}</p>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
