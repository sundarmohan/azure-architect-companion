const { chromium } = require("playwright-core");

const origin = "https://98.130.117.140/";
const username = process.env.MONITORAI_BROWSER_USERNAME;
const password = process.env.MONITORAI_BROWSER_PASSWORD;
const executablePath = process.env.MONITORAI_BROWSER_EXECUTABLE;

if (!username || !password || !executablePath) {
  throw new Error("Browser verification credentials or executable path are unavailable.");
}

async function run() {
  const browser = await chromium.launch({ executablePath, headless: true });
  try {
    const page = await browser.newPage();
    const responses = [];
    page.on("response", (response) => {
      if (response.url().includes("/api/")) responses.push({ url: response.url(), status: response.status() });
    });

    await page.goto(origin, { waitUntil: "networkidle", timeout: 30_000 });
    await page.getByLabel("Username").fill(username);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.getByRole("navigation", { name: "Workspace navigation" }).waitFor({ timeout: 30_000 });

    await page.getByRole("button", { name: "Azure Connection" }).click();
    await page.getByRole("heading", { name: "Azure Connection" }).waitFor();
    await Promise.all([
      page.waitForResponse((response) => response.url().includes("/api/settings/azure/test") && response.request().method() === "POST"),
      page.getByRole("button", { name: "Test connection" }).click(),
    ]);

    await page.getByRole("button", { name: "Azure Inventory" }).click();
    await page.getByRole("heading", { name: "Azure Inventory" }).waitFor();
    const refresh = page.getByRole("button", { name: /Refresh inventory/ });
    await Promise.all([
      page.waitForResponse((response) => response.url().includes("/api/azure/inventory/refresh") && response.request().method() === "POST"),
      refresh.click(),
    ]);

    const failures = responses.filter(({ status }) => status >= 500);
    const azureResponses = responses.filter(({ url }) => url.includes("/settings/azure/test") || url.includes("/azure/inventory/refresh"));
    if (azureResponses.length !== 2 || failures.length) {
      throw new Error(JSON.stringify({ azureResponses, failures }));
    }
    console.log(JSON.stringify({ azureResponses, failures }));
  } finally {
    await browser.close();
  }
}

run().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
