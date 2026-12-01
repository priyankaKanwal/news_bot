import { defineConfig } from "vitest/config";

export default defineConfig({
  // Windows: a terminal whose cwd uses a lowercase drive letter ("c:\...") makes
  // vitest load itself under two path spellings and fail with "failed to find
  // the current suite". Normalizing the drive letter avoids it.
  root: process.cwd().replace(/^[a-z]:/, (d) => d.toUpperCase()),
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});
