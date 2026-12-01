/**
 * Typed, validated configuration. Port of rag/config.py plus the env vars
 * read by backend/database.py and ingestion/scheduler.py.
 *
 * loadConfig() is a pure function of an env object, so tests can pass their own.
 * Invalid values throw at startup instead of failing on the first request.
 */
import { config as loadDotenv } from "dotenv";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { z } from "zod";

// The .env file lives at the repo root and is shared with the Python app
// while both exist.
const ROOT_ENV = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../../.env",
);

// Env values arrive as strings; "" (a blank line in .env) means "unset".
const blankToUndefined = (v: unknown) => (v === "" ? undefined : v);

const num = (def: number) =>
  z.preprocess(
    (v) => (v === undefined || v === "" ? def : Number(v)),
    z.number().finite(),
  );
const int = (def: number, min: number, max: number) =>
  z.preprocess(
    (v) => (v === undefined || v === "" ? def : Number(v)),
    z.number().int().min(min).max(max),
  );
const str = (def: string) =>
  z.preprocess(blankToUndefined, z.string().trim().default(def));
const optionalStr = z.preprocess(blankToUndefined, z.string().trim().optional());

const unitInterval = (name: string) =>
  num(0).pipe(
    z.number().min(0, `${name} must be between 0 and 1.`).max(1, `${name} must be between 0 and 1.`),
  );

const envSchema = z.object({
  PORT: int(8000, 1, 65535),
  CORS_ORIGIN: str("http://localhost:5173"),

  // Same default credentials as docker-compose.yml. The "+psycopg" driver
  // suffix is SQLAlchemy syntax; it is stripped so one .env serves both apps.
  DATABASE_URL: str("postgresql://news_bot:news_bot_dev@localhost:5434/news_bot"),
  QDRANT_URL: str("http://localhost:6333"),
  COLLECTION_NAME: str("news_articles_jina"),

  // Provider keys. Optional in Step 1 (nothing calls the APIs yet); they become
  // required in the steps that first use them.
  JINA_API_KEY: optionalStr,
  GEMINI_API_KEY: optionalStr,
  GOOGLE_API_KEY: optionalStr,
  JINA_EMBEDDING_MODEL: str("jina-embeddings-v3"),
  JINA_RERANKER_MODEL: str("jina-reranker-v2-base-multilingual"),
  EMBEDDING_DIMENSIONS: int(1024, 1, 8192),
  GEMINI_MODEL: str("gemini-2.5-flash"),

  // Retrieval. Thresholds were tuned for bge; retune for Jina in Step 9.
  RETRIEVE_TOP_K: int(10, 1, 100),
  SCORE_THRESHOLD: unitInterval("SCORE_THRESHOLD").default(0.7),
  RERANK_TOP_N: int(3, 1, 100),
  USE_RERANKER: z.preprocess((v) => v !== "0", z.boolean()),
  NEAR_DUPLICATE_THRESHOLD: unitInterval("NEAR_DUPLICATE_THRESHOLD").default(0.92),

  // Schedules (same defaults as ingestion/scheduler.py).
  INGESTION_TIMEZONE: str("Asia/Kolkata"),
  INGESTION_SCHEDULE_HOUR: int(2, 0, 23),
  INGESTION_SCHEDULE_MINUTE: int(0, 0, 59),
  CLEANUP_SCHEDULE_HOUR: int(3, 0, 23),
  CLEANUP_SCHEDULE_MINUTE: int(0, 0, 59),
});

export interface Config {
  port: number;
  corsOrigin: string;
  databaseUrl: string;
  qdrantUrl: string;
  collectionName: string;
  jinaApiKey: string | undefined;
  geminiApiKey: string | undefined;
  jinaEmbeddingModel: string;
  jinaRerankerModel: string;
  embeddingDimensions: number;
  geminiModel: string;
  llmTemperature: number;
  retrieveTopK: number;
  scoreThreshold: number;
  rerankTopN: number;
  useReranker: boolean;
  nearDuplicateThreshold: number;
  ingestionTimezone: string;
  ingestionHour: number;
  ingestionMinute: number;
  cleanupHour: number;
  cleanupMinute: number;
}

export function loadConfig(env: NodeJS.ProcessEnv = process.env): Config {
  const e = envSchema.parse(env);

  return {
    port: e.PORT,
    corsOrigin: e.CORS_ORIGIN,
    databaseUrl: e.DATABASE_URL.replace(/^(postgres(?:ql)?)\+\w+:/, "$1:"),
    qdrantUrl: e.QDRANT_URL,
    collectionName: e.COLLECTION_NAME,
    jinaApiKey: e.JINA_API_KEY,
    // Your existing .env calls it GOOGLE_API_KEY; accept either name.
    geminiApiKey: e.GEMINI_API_KEY ?? e.GOOGLE_API_KEY,
    jinaEmbeddingModel: e.JINA_EMBEDDING_MODEL,
    jinaRerankerModel: e.JINA_RERANKER_MODEL,
    embeddingDimensions: e.EMBEDDING_DIMENSIONS,
    geminiModel: e.GEMINI_MODEL,
    llmTemperature: 0,
    retrieveTopK: e.RETRIEVE_TOP_K,
    scoreThreshold: e.SCORE_THRESHOLD,
    rerankTopN: e.RERANK_TOP_N,
    useReranker: e.USE_RERANKER,
    nearDuplicateThreshold: e.NEAR_DUPLICATE_THRESHOLD,
    ingestionTimezone: e.INGESTION_TIMEZONE,
    ingestionHour: e.INGESTION_SCHEDULE_HOUR,
    ingestionMinute: e.INGESTION_SCHEDULE_MINUTE,
    cleanupHour: e.CLEANUP_SCHEDULE_HOUR,
    cleanupMinute: e.CLEANUP_SCHEDULE_MINUTE,
  };
}

/** Load the root .env, then validate process.env. Call once, at startup. */
export function loadConfigFromEnvFile(): Config {
  loadDotenv({ path: ROOT_ENV, quiet: true });
  return loadConfig(process.env);
}
