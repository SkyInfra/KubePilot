import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { fileURLToPath, URL } from "node:url";

const destination = fileURLToPath(
  new URL("../../artifacts/screenshots/", import.meta.url),
);
await mkdir(destination, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const pages = [
    "command",
    "topology",
    "incidents",
    "algorithms",
    "recovery",
    "optimization",
    "knowledge",
    "chaos",
    "reports",
    "diagnostics",
  ];
  for (const name of pages) {
    await page.goto(`http://127.0.0.1:5173/#${name}`);
    await page.locator(".screen section").first().waitFor();
    if (name === "command")
      await page.locator(".recharts-area").first().waitFor();
    if (name === "algorithms") {
      await page.getByRole("button", { name: "Run experiment" }).click();
      await page
        .getByRole("heading", { name: "Algorithm comparison" })
        .waitFor();
      await page.getByRole("button", { name: "Step" }).click();
    }
    if (name === "optimization") {
      await page.getByRole("button", { name: "Run optimization" }).click();
      await page
        .getByRole("heading", { name: "Fitness convergence" })
        .waitFor();
    }
    if (name === "knowledge") {
      await page
        .getByRole("columnheader", { name: "Direct or transitive provider" })
        .waitFor();
    }
    if (name === "diagnostics") {
      const terminal = await page.context().newPage();
      await terminal.setViewportSize({ width: 850, height: 145 });
      await terminal.setContent(
        '<body style="margin:18px;background:#0b1424;color:#f8f7f4;font:24px monospace">kubectl get pods<br>payment 0/1 CrashLoopBackOff</body>',
      );
      const buffer = await terminal.screenshot();
      await writeFile(destination + "../terminal-evidence.png", buffer);
      await terminal.close();
      await page.getByLabel("Choose screenshot").setInputFiles({
        name: "kubernetes-terminal.png",
        mimeType: "image/png",
        buffer,
      });
      await page.getByRole("button", { name: "Analyze screenshot" }).click();
      await page
        .getByAltText("Processed screenshot with sensitive lines redacted")
        .waitFor();
    }
    await page.screenshot({
      path: destination + name + ".png",
      fullPage: true,
      animations: "disabled",
    });
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("http://127.0.0.1:5173/#command");
  await page.getByRole("heading", { name: "Resource utilization" }).waitFor();
  await page.screenshot({
    path: destination + "command-mobile.png",
    fullPage: true,
    animations: "disabled",
  });
  console.log("Captured ten desktop screens and the mobile Command Center.");
} finally {
  await browser.close();
}
