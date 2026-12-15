import { expect, test, type Page } from "@playwright/test";

const screens = [
  "Command Center",
  "Infrastructure Topology",
  "Incident Analysis",
  "Autonomous Recovery",
  "AI Algorithm Laboratory",
  "Resource Optimization",
  "Knowledge Base",
  "Visual Diagnostics",
  "Chaos Engineering",
  "Performance Reports",
];

async function navigate(page: Page, title: string) {
  await page
    .getByRole("navigation")
    .getByRole("link", { name: title, exact: true })
    .click();
  await expect(
    page.getByRole("heading", { level: 1, name: title }),
  ).toBeVisible();
}

test("all dashboard routes and mobile navigation", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Resource utilization" }),
  ).toBeVisible();
  for (const name of screens) await navigate(page, name);
  await page.setViewportSize({ width: 390, height: 844 });
  for (const title of screens) {
    await page.getByRole("button", { name: "Open navigation" }).click();
    await navigate(page, title);
    await expect(
      page.getByRole("button", { name: "Open navigation" }),
    ).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
      title,
    ).toBeLessThanOrEqual(390);
  }
  expect(errors).toEqual([]);
});

test("search controls, optimization, Prolog and reports use the API", async ({
  page,
}) => {
  await page.goto("/");
  await navigate(page, "AI Algorithm Laboratory");
  await page.getByRole("button", { name: "Run experiment" }).click();
  await expect(
    page.getByRole("heading", { name: "Algorithm comparison" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Step" }).click();
  await expect(page.getByText(/Step 2 of/)).toBeVisible();
  await page.getByRole("button", { name: "Reset" }).click();
  await expect(page.getByText(/Step 1 of/)).toBeVisible();
  await navigate(page, "Resource Optimization");
  await page.getByRole("button", { name: "Run optimization" }).click();
  await expect(
    page.getByRole("heading", { name: "Fitness convergence" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Solve constraints" }).click();
  await expect(page.getByText("Feasible assignment")).toBeVisible();
  await navigate(page, "Knowledge Base");
  await expect(
    page.getByRole("columnheader", { name: "Direct or transitive provider" }),
  ).toBeVisible();
  await navigate(page, "Performance Reports");
  await expect(
    page.getByRole("heading", { name: "Search benchmarks" }),
  ).toBeVisible();
});

test("real screenshot OCR and a processed preview", async ({ page }) => {
  const terminal = await page.context().newPage();
  await terminal.setViewportSize({ width: 850, height: 145 });
  await terminal.setContent(
    '<body style="margin:18px;background:#fff;color:#111;font:28px monospace">kubectl get pods<br>payment 0/1 CrashLoopBackOff</body>',
  );
  const screenshot = await terminal.screenshot();
  await terminal.close();
  await page.goto("/");
  await navigate(page, "Visual Diagnostics");
  await page.getByLabel("Choose screenshot").setInputFiles({
    name: "kubernetes-terminal.png",
    mimeType: "image/png",
    buffer: screenshot,
  });
  await page.getByRole("button", { name: "Analyze screenshot" }).click();
  await expect(
    page.getByAltText("Processed screenshot with sensitive lines redacted"),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "CrashLoopBackOff", exact: true }),
  ).toBeVisible();
  await expect(page.locator(".ocr-image span").first()).toBeVisible();
  await page
    .getByRole("combobox", { name: "Screenshot zoom" })
    .selectOption("200");
  await expect(page.locator(".ocr-image")).toHaveCSS("max-width", "none");
  await page
    .getByRole("combobox", { name: "Extracted text version" })
    .selectOption("raw");
  await expect(page.locator("pre")).toContainText("CrashLoopBackOff");
  await page.getByLabel("Show OCR bounds").uncheck();
  await expect(page.locator(".ocr-image span")).toHaveCount(0);
});

test("live chart, topology and recovery dry run", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Lab connected")).toBeVisible();
  await expect(page.locator(".recharts-area").first()).toBeVisible();
  await page
    .getByRole("combobox", { name: "Metric", exact: true })
    .selectOption("requests");
  await expect(
    page.getByText("Prometheus history · dedicated Kubernetes lab"),
  ).toBeVisible();
  await expect(page.locator(".recharts-area").first()).toBeVisible();
  await navigate(page, "Infrastructure Topology");
  await page.locator(".react-flow__node").filter({ hasText: "redis" }).click();
  await page.getByRole("button", { name: "Run traversal" }).click();
  await expect(page.getByText(/Visit order · redis → cart/)).toBeVisible();
  await navigate(page, "Chaos Engineering");
  await page.getByRole("button", { name: "Validate dry run" }).click();
  const recoveryState = await (await page.request.get("/api/recovery")).json();
  const approval = page.getByRole("button", { name: "Approve experiment" });
  if (recoveryState.stopped || recoveryState.mode === "disabled") {
    await expect(approval).toBeDisabled();
    await expect(
      page.getByText("validated", { exact: true }).first(),
    ).toBeVisible();
    return;
  }
  await expect(approval).toBeEnabled();
  await page.getByRole("button", { name: "Approve experiment" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("communicates loading and disconnected errors", async ({ page }) => {
  await page.routeWebSocket("**/api/events", (socket) => socket.close());
  let releaseSnapshot: () => void = () => {};
  const requested = new Promise<void>((resolve) => {
    releaseSnapshot = resolve;
  });
  await page.route("**/api/snapshot", async (route) => {
    await requested;
    await route.fulfill({
      status: 503,
      json: { detail: "Monitoring unavailable" },
    });
  });
  await page.goto("/");
  await expect(page.getByRole("status", { name: "Loading" })).toBeVisible();
  releaseSnapshot();
  await expect(
    page.getByRole("alert").getByText("Backend unavailable"),
  ).toBeVisible();
  await expect(page.getByText("Monitoring unavailable")).toBeVisible();
});

test("live-demand placement and scoped rollout preview", async ({ page }) => {
  await page.goto("/");
  await navigate(page, "Resource Optimization");
  await page
    .getByRole("combobox", { name: "Placement input" })
    .selectOption("live");
  await page.getByRole("button", { name: "Run optimization" }).click();
  await expect(
    page.getByText("Declared lab requests and observed usage"),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Worker capacity" }),
  ).toBeVisible();
  await page
    .getByRole("slider", { name: "Select optimization step" })
    .fill("4");
  await expect(page.getByText("Generation 4", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Generation mechanics" }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "Elite survivors" }),
  ).toBeVisible();

  await navigate(page, "Autonomous Recovery");
  await page
    .getByRole("combobox", { name: "Deployment recovery action" })
    .selectOption("reschedule");
  await page.getByRole("button", { name: "Preview rollout" }).click();
  await expect(
    page.getByRole("cell", { name: "Replace pod through rolling update" }),
  ).toBeVisible();
  const live = await (await page.request.get("/api/recovery")).json();
  if (live.stopped) {
    await expect(
      page.getByRole("button", { name: "Approve rollout" }),
    ).toBeDisabled();
  }
});

test("live capacity rejection and model CSP expose their blocking constraints", async ({
  page,
}) => {
  await page.goto("/");
  await navigate(page, "Autonomous Recovery");
  await page.getByRole("button", { name: "Check capacity" }).click();
  await expect(
    page.getByText("Capacity rejected", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText(/1 additional pod\(s\) required, 0 fit/),
  ).toBeVisible();
  await page.getByRole("spinbutton", { name: "CPU (mCPU)" }).fill("30");
  await page.getByRole("button", { name: "Check capacity" }).click();
  await expect(
    page.getByText("Capacity feasible", { exact: true }),
  ).toBeVisible();
  await navigate(page, "Resource Optimization");
  await page
    .getByRole("combobox", { name: "CSP capacity scenario" })
    .selectOption("single");
  await page.getByRole("button", { name: "Solve constraints" }).click();
  await expect(
    page.getByText("No feasible assignment", { exact: true }),
  ).toBeVisible();
  await page.getByText("Assignment and rejection trace").click();
  await expect(
    page.getByRole("cell", { name: "Rejected: empty domain" }).first(),
  ).toBeVisible();
});
