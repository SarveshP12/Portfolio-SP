import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  // Playwright fixtures receive a callback named `use`; it is not React's use() hook.
  { files: ["e2e/**"], rules: { "react-hooks/rules-of-hooks": "off" } },
  globalIgnores([".next/**", ".next-e2e/**", "playwright-report/**", "e2e/artifacts/**", "out/**", "build/**", "next-env.d.ts", "backend/**"]),
]);
