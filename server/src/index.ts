import { createApp } from "./app.js";
import { loadConfigFromEnvFile } from "./config.js";
import { createDb } from "./db/client.js";
import { ensureSchema } from "./db/ensureSchema.js";

const config = loadConfigFromEnvFile();
const { db, close: closeDb } = createDb(config.databaseUrl);
await ensureSchema(db); // fail fast if Postgres is unreachable

const app = createApp(config);

const server = app.listen(config.port, () => {
  console.log(`AI News Intelligence API listening on http://localhost:${config.port}`);
});

// Graceful shutdown: stop accepting connections, let in-flight requests finish,
// then release database connections.
for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.on(signal, () => {
    server.close(() => {
      void closeDb().finally(() => process.exit(0));
    });
  });
}
