import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

export default tseslint.config(
  { ignores: ["dist", "public"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    plugins: { "react-hooks": reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      // React escapes text by default; this is the one way to switch that off.
      "no-restricted-syntax": [
        "error",
        { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: "XSS risk: render text instead." },
      ],
      "no-eval": "error",
      "no-implied-eval": "error",
    },
  },
  // the service worker runs outside the page, with its own globals
  {
    files: ["src/sw.js"],
    languageOptions: {
      globals: Object.fromEntries(["self", "caches", "location", "fetch", "URL", "Response", "__FILES__"].map((name) => [name, "readonly"])),
    },
  },
);
