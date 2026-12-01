import { sql } from "drizzle-orm";
import type { Db } from "./client.js";

/**
 * Create the tables if they don't exist. Port of Base.metadata.create_all() in
 * backend/main.py's lifespan: a no-op on your existing database, and it
 * bootstraps a fresh one. The DDL mirrors schema.ts (verified by db.test.ts).
 */
export async function ensureSchema(db: Db): Promise<void> {
  await db.execute(sql`
    CREATE TABLE IF NOT EXISTS conversations (
      id uuid PRIMARY KEY,
      title varchar(120) NOT NULL,
      created_at timestamptz NOT NULL,
      updated_at timestamptz NOT NULL
    )`);

  await db.execute(sql`
    CREATE TABLE IF NOT EXISTS chat_messages (
      id uuid PRIMARY KEY,
      conversation_id uuid NOT NULL
        CONSTRAINT chat_messages_conversation_id_fkey
        REFERENCES conversations(id) ON DELETE CASCADE,
      role varchar(20) NOT NULL
        CONSTRAINT ck_chat_messages_role CHECK (role IN ('user', 'assistant')),
      content text NOT NULL,
      sources json NOT NULL,
      created_at timestamptz NOT NULL
    )`);
  await db.execute(sql`
    CREATE INDEX IF NOT EXISTS ix_chat_messages_conversation_created
    ON chat_messages (conversation_id, created_at)`);

  await db.execute(sql`
    CREATE TABLE IF NOT EXISTS articles (
      article_id varchar(36) PRIMARY KEY,
      title text NOT NULL,
      content text NOT NULL,
      url text NOT NULL,
      publisher varchar(255) NOT NULL,
      category varchar(120) NOT NULL,
      published_at timestamptz NOT NULL,
      guid text,
      author varchar(255),
      image_url text,
      ingested_at timestamptz NOT NULL
    )`);
  await db.execute(sql`
    CREATE INDEX IF NOT EXISTS ix_articles_published_at
    ON articles (published_at)`);
}
