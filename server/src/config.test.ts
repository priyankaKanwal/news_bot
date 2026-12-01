import { describe, expect, it } from "vitest";
import { loadConfig } from "./config.js";

describe("loadConfig", () => {
  it("uses the same defaults as the Python app", () => {
    const c = loadConfig({});
    expect(c.port).toBe(8000);
    expect(c.retrieveTopK).toBe(10);
    expect(c.scoreThreshold).toBe(0.7);
    expect(c.rerankTopN).toBe(3);
    expect(c.useReranker).toBe(true);
    expect(c.nearDuplicateThreshold).toBe(0.92);
    expect(c.ingestionTimezone).toBe("Asia/Kolkata");
    expect([c.ingestionHour, c.ingestionMinute]).toEqual([2, 0]);
    expect([c.cleanupHour, c.cleanupMinute]).toEqual([3, 0]);
    expect(c.qdrantUrl).toBe("http://localhost:6333");
  });

  it("strips the SQLAlchemy driver suffix from DATABASE_URL", () => {
    const c = loadConfig({
      DATABASE_URL: "postgresql+psycopg://u:p@localhost:5434/db",
    });
    expect(c.databaseUrl).toBe("postgresql://u:p@localhost:5434/db");
  });

  it("treats blank values as unset", () => {
    const c = loadConfig({ PORT: "", GEMINI_API_KEY: "" });
    expect(c.port).toBe(8000);
    expect(c.geminiApiKey).toBeUndefined();
  });

  it("accepts GOOGLE_API_KEY as a fallback for GEMINI_API_KEY", () => {
    expect(loadConfig({ GOOGLE_API_KEY: "g" }).geminiApiKey).toBe("g");
    expect(loadConfig({ GOOGLE_API_KEY: "g", GEMINI_API_KEY: "m" }).geminiApiKey).toBe("m");
  });

  it("disables the reranker only when USE_RERANKER=0", () => {
    expect(loadConfig({ USE_RERANKER: "0" }).useReranker).toBe(false);
    expect(loadConfig({ USE_RERANKER: "1" }).useReranker).toBe(true);
  });

  it("fails fast on invalid values", () => {
    expect(() => loadConfig({ INGESTION_SCHEDULE_HOUR: "24" })).toThrow();
    expect(() => loadConfig({ PORT: "abc" })).toThrow();
    expect(() => loadConfig({ NEAR_DUPLICATE_THRESHOLD: "1.5" })).toThrow(
      /between 0 and 1/,
    );
  });
});
