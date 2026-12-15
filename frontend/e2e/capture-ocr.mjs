/* global document */

import { chromium } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import process from "node:process";

const directory = resolve(process.argv[2] || "artifacts/ocr-real");
const sources = JSON.parse(
  await readFile(resolve(directory, "sources.json"), "utf8"),
);
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const source of sources) {
    const page = await browser.newPage({
      viewport: { width: source.width, height: source.height },
    });
    await page.setContent(
      "<!doctype html><html lang='en'><title>Local lab output</title><body><pre></pre></body></html>",
    );
    await page.evaluate((item) => {
      const light = item.theme === "light";
      document.body.style.background = light ? "#f7f8fa" : "#0b1424";
      document.body.style.color = light ? "#202734" : "#edf3fa";
      const output = document.querySelector("pre");
      output.style.cssText = `margin:16px;font:${item.font}px/1.38 monospace;white-space:pre-wrap;overflow-wrap:anywhere`;
      output.textContent = item.transcript;
    }, source);
    await page.screenshot({
      path: resolve(directory, source.id + ".png"),
      fullPage: true,
    });
    await page.close();
  }
} finally {
  await browser.close();
}
