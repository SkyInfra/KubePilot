import js from "@eslint/js";
import ts from "typescript-eslint";

export default ts.config(
  { ignores: ["dist", "test-results", "playwright-report"] },
  js.configs.recommended,
  {
    files: ["e2e/*.mjs"],
    languageOptions: { globals: { console: "readonly" } },
  },
  ...ts.configs.recommended,
);
