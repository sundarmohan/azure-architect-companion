interface Area {
  label: string;
  slug: string;
  description: string;
  sections: ReadonlyArray<readonly [slug: string, label: string]>;
}

export const areas: readonly Area[] = [
  { label: "Dashboard", slug: "", description: "Executive overview", sections: [] },
  {
    label: "Architecture Studio", slug: "architecture",
    description: "Design cloud architectures and track reviews.",
    sections: [["design-studio", "Design Studio"], ["drafts", "Drafts"], ["completed", "Completed"],
      ["approved", "Approved Architectures"]],
  },
  {
    label: "Operations", slug: "operations",
    description: "Review resource health, network activity, and recovery.",
    sections: [["health", "Resource Health"], ["idle", "Unused / Idle"],
      ["traffic", "Network Traffic"], ["topology", "Topology"], ["alerts", "Alerts"], ["backups", "Backups"]],
  },
  {
    label: "Governance", slug: "governance",
    description: "Track compliance, cloud posture, audits, and cost.",
    sections: [["compliance", "Compliance"], ["cspm", "CSPM"], ["auditor", "Auditor"], ["cost", "Cost Intelligence"]],
  },
  {
    label: "DevSecOps", slug: "devsecops",
    description: "Review pipeline security and authorized assessment records.",
    sections: [["pipeline", "Pipeline Security"], ["cybersecurity", "Cybersecurity"],
      ["assessments", "Ethical Hacking"], ["azure-devops", "Azure DevOps"], ["github", "GitHub"]],
  },
  { label: "Incident & RCA", slug: "incidents", description: "Review incidents and supporting evidence.",
    sections: [["incidents", "Incidents"], ["rca", "Root Cause"]] },
  {
    label: "Reports", slug: "reports",
    description: "Find published reports across your workspace.",
    sections: [["architecture", "Architecture"], ["operations", "Operations"], ["governance", "Governance"],
      ["incidents", "Incident & RCA"], ["devsecops", "DevSecOps"]],
  },
  {
    label: "Settings", slug: "settings",
    description: "Manage workspace settings, access, and audit history.",
    sections: [["application", "Application"], ["access", "Users & Roles"], ["connections", "Cloud Connections"],
      ["notifications", "Email & Notifications"], ["audit", "Audit History"]],
  },
];
