import cors from "cors";
import express, { type Express, type NextFunction, type Request, type Response } from "express";
import type { Config } from "./config.js";

/**
 * Build the Express app. Kept separate from index.ts (which listens on a port)
 * so tests can exercise it in-process without opening sockets.
 */
export function createApp(config: Config): Express {
  const app = express();
  app.disable("x-powered-by"); // don't advertise the framework

  app.use(
    cors({
      origin: config.corsOrigin,
      credentials: true,
      exposedHeaders: ["X-Conversation-ID"],
    }),
  );
  app.use(express.json());

  // Same route and payload as FastAPI's /api/health.
  app.get("/api/health", (_req, res) => {
    res.json({
      status: "success",
      message: "AI News Intelligence backend is running!",
    });
  });

  app.use((_req, res) => {
    res.status(404).json({ detail: "Not Found" });
  });

  // Error handler (Express requires all 4 args). Never leak internals to clients.
  app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
    console.error(err);
    res.status(500).json({ detail: "Internal Server Error" });
  });

  return app;
}
