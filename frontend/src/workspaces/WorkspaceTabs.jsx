export default function WorkspaceTabs({ tabs, active, onChange, label }) {
  return <div className="monitor-tabs intel-tabs" role="tablist" aria-label={label}>
    {tabs.map(([id, title]) => <button key={id} type="button" role="tab" aria-selected={active === id}
      className={`monitor-tab ${active === id ? "active" : ""}`} onClick={() => onChange(id)}>{title}</button>)}
  </div>;
}
