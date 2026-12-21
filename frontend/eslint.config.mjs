import tseslint from "typescript-eslint";

export default [
  { ignores: ["dist/**", "playwright-report/**", "test-results/**"] },
  ...tseslint.configs.recommended,
  { files: ["src/**/*.{ts,tsx}", "e2e/**/*.ts", "*.config.ts"], rules: {} },
];
