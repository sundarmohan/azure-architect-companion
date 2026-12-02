import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { chromium } from "playwright-core";

const origin = process.env.MONITORAI_V3_SMOKE_URL;
const browserPath = process.env.MONITORAI_V3_SMOKE_BROWSER;
const username = process.env.MONITORAI_V3_SMOKE_USERNAME;
const password = process.env.MONITORAI_V3_SMOKE_PASSWORD;
const settingsName = process.env.MONITORAI_V3_SMOKE_SETTINGS_NAME;
if (!origin || !browserPath || !username || !password || !settingsName) {
  throw new Error("Set the V3 smoke URL, browser executable, and test sign-in credentials.");
}

const site = new URL(origin);
if (!["localhost", "127.0.0.1"].includes(site.hostname)) {
  throw new Error("This mutation smoke test requires an isolated loopback fixture.");
}

const sections = {
  "Architecture Studio": ["Design Studio", "Drafts", "Completed", "Approved Architectures"],
  Operations: ["Resource Health", "Unused / Idle", "Network Traffic", "Topology", "Alerts", "Backups"],
  Governance: ["Compliance", "CSPM", "Auditor", "Cost Intelligence"],
  DevSecOps: ["Pipeline Security", "Cybersecurity", "Ethical Hacking", "Azure DevOps", "GitHub"],
  "Incident & RCA": ["Incidents", "Root Cause"],
  Reports: ["Architecture", "Operations", "Governance", "Incident & RCA", "DevSecOps"],
  Settings: ["Application", "Users & Roles", "Cloud Connections", "Email & Notifications", "Audit History"],
};

const browser = await chromium.launch({ executablePath: browserPath, headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  const login = async (name, secret) => {
    await page.getByLabel("Username", { exact: true }).fill(name);
    await page.getByLabel("Password", { exact: true }).fill(secret);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
  };
  const navigate = async (area, section) => {
    const nav = page.getByRole("navigation", { name: "Main navigation" });
    const toggle = nav.getByRole("button", { name: area, exact: true });
    if (await toggle.getAttribute("aria-expanded") !== "true") await toggle.click();
    await nav.getByRole("link", { name: section, exact: true }).click();
    await page.getByRole("heading", { name: section, exact: true, level: 1 }).waitFor();
  };

  if (process.argv.includes("--check-restart")) {
    await page.goto(new URL("/#/settings/application", site).href);
    await login(username, password);
    const displayName = page.getByLabel("Display name");
    await displayName.waitFor();
    assert.equal(await displayName.inputValue(), settingsName);
    await navigate("Settings", "Users & Roles");
    const persisted = page.getByRole("combobox", { name: /^Role for browser-[a-f0-9]{12}$/ });
    await persisted.waitFor();
    assert.equal(await persisted.inputValue(), "operator");
    console.log("Passed browser smoke: application settings and assigned role persisted after restart.");
    process.exitCode = 0;
  } else {
  await page.goto(new URL("/#/settings/access", site).href);
  await page.getByRole("heading", { name: "Sign in", exact: true }).waitFor();
  assert.equal(await page.getByRole("navigation", { name: "Main navigation" }).count(), 0);
  await login(username, password);
  await page.getByRole("heading", { name: "Users & Roles", exact: true }).waitFor();
  await page.getByRole("link", { name: "Dashboard", exact: true }).first().click();
  await page.getByRole("heading", { name: "Dashboard", exact: true }).waitFor();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  for (const [area, pages] of Object.entries(sections)) {
    for (const section of pages) await navigate(area, section);
  }

  await navigate("Settings", "Application");
  await page.getByLabel("Display name").fill(settingsName);
  await page.getByRole("button", { name: "Save settings" }).click();
  await page.getByText("Settings saved.", { exact: true }).waitFor();

  await navigate("Settings", "Users & Roles");
  const member = `browser-${randomBytes(6).toString("hex")}`;
  const memberPassword = randomBytes(24).toString("base64url");
  const createForm = page.locator("form").filter({ has: page.getByRole("heading", { name: "Add user" }) });
  await createForm.getByLabel("Username").fill(member);
  await createForm.getByLabel("Initial password").fill(memberPassword);
  await createForm.getByRole("button", { name: "Create user" }).click();
  await page.getByText("User created.", { exact: true }).waitFor();
  await page.getByLabel(`Role for ${member}`).selectOption("operator");
  await page.getByText("Role updated.", { exact: true }).waitFor();
  await page.reload();
  await page.getByLabel(`Role for ${member}`).waitFor();
  assert.equal(await page.getByLabel(`Role for ${member}`).inputValue(), "operator");
  await navigate("Settings", "Audit History");
  await page.getByRole("table").waitFor();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("heading", { name: "Sign in", exact: true }).waitFor();

  await page.goto(new URL("/#/settings/access", site).href);
  await login(member, memberPassword);
  await page.getByText("Role: operator", { exact: true }).waitFor();
  assert.equal(await page.getByRole("heading", { name: "Workspace users" }).count(), 0);
  await navigate("Settings", "Audit History");
  await page.getByText("Your workspace role does not grant access to audit history.").waitFor();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("heading", { name: "Sign in", exact: true }).waitFor();
  console.log("Passed browser smoke: protected routes, sign-in, all navigation, mobile layout, users, roles, audit, and logout.");
  }
} finally {
  await browser.close();
}
