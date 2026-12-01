import { drizzle } from "drizzle-orm/node-postgres";
import pg from "pg";
import * as schema from "./schema.js";

export type Db = ReturnType<typeof createDb>["db"];

/**
 * Create a pooled Postgres connection. Equivalent of backend/database.py's
 * engine + SessionLocal: one pool per process, connections borrowed per query.
 */
export function createDb(databaseUrl: string) {
  const pool = new pg.Pool({
    connectionString: databaseUrl,
    max: 10,
    connectionTimeoutMillis: 5_000,
  });

  // An idle client can error (e.g. Postgres restarts). Without a listener Node
  // treats it as an uncaught exception and kills the process.
  pool.on("error", (err) => console.error("Postgres pool error:", err.message));

  const db = drizzle(pool, { schema });
  return { db, pool, close: () => pool.end() };
}
