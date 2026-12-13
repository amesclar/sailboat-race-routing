import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

export default tseslint.config(
  // `src/vendor` holds the copies from amesclar/repo-tools (SCRUM-650) at their tagged bytes, with
  // their own eslint config and their own suite in this repository's vitest run. Linting them here
  // would mean editing them to satisfy this repo's rules, which the pin exists to prevent.
  { ignores: ["dist", "coverage", "node_modules", "src/vendor"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.{ts,tsx}"],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    plugins: {
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": "warn",
    },
  },
  {
    // `scripts/` is the dev loop's own code: `ensure-modules.mjs` runs under Node before Vite does.
    // `playwright.config.ts` is read by the Node process the suite starts, not by the browser.
    files: ["vite.config.ts", "playwright.config.ts", "eslint.config.js", "scripts/**/*.mjs"],
    languageOptions: {
      globals: globals.node,
    },
  },
);
