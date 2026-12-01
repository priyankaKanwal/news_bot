/**
 * Integration tests against the real Docker Postgres (docker compose up -d postgres).
 * Skipped automatically when the database is unreachable. Writes happen inside a
 * transaction that is always rolled back, so your data is never touched.
 */
import { eq, getTableColumns, getTableName, sql } from "drizzle-orm";
import type { PgTable } from "drizzle-orm/pg-core";
import { afterAll, describe, expect, it } from "vitest";
import { loadConfigFromEnvFile } from "../config.js";
import { createDb, type Db } from "./client.js";
import { ensureSchema } from "./ensureSchema.js";
import { articles, chatMessages, conversations } from "./schema.js";

const { db, close } = createDb(loadConfigFromEnvFile().databaseUrl);
const dbUp = await db.execute(sql`select 1`).then(
  () => true,
  () => false,
);
afterAll(close);

class Rollback extends Error {}

/** Run `fn` in a transaction and always roll back, returning fn's result. */
async function rolledBack<T>(fn: (tx: Db) => Promise<T>): Promise<T> {
  let result!: T;
  await db
    .transaction(async (tx) => {
      result = await fn(tx as unknown as Db);
      throw new Rollback();
    })
    .catch((e) => {
      if (!(e instanceof Rollback)) throw e;
    });
  return result;
}

describe.skipIf(!dbUp)("postgres data layer", () => {
  it.each([
    ["conversations", conversations],
    ["chat_messages", chatMessages],
    ["articles", articles],
  ] as [string, PgTable][])("schema.ts matches the live %s table", async (name, table) => {
    expect(getTableName(table)).toBe(name);

    const { rows } = await db.execute<{ name: string; type: string; notnull: boolean }>(sql`
      SELECT a.attname AS name,
             format_type(a.atttypid, a.atttypmod) AS type,
             a.attnotnull AS notnull
      FROM pg_attribute a
      WHERE a.attrelid = ${`public.${name}`}::regclass
        AND a.attnum > 0 AND NOT a.attisdropped`);

    const actual = Object.fromEntries(
      rows.map((r) => [r.name, `${r.type.replace("character varying", "varchar")}|${r.notnull}`]),
    );
    const expected = Object.fromEntries(
      Object.values(getTableColumns(table)).map((c) => [c.name, `${c.getSQLType()}|${c.notNull}`]),
    );
    expect(expected).toEqual(actual);
  });

  it("ensureSchema is a no-op on an existing database", async () => {
    await expect(ensureSchema(db)).resolves.toBeUndefined();
  });

  it("reads the existing articles", async () => {
    const [first] = await db.select().from(articles).limit(1);
    expect(first?.publishedAt).toBeInstanceOf(Date);
  });

  it("round-trips a conversation with messages, sources and cascade delete", async () => {
    await rolledBack(async (tx) => {
      const [conv] = await tx.insert(conversations).values({ title: "test" }).returning();
      expect(conv!.createdAt).toBeInstanceOf(Date);

      const sources = [{ title: "T", publisher: "P", url: "http://x", score: 0.9 }];
      await tx.insert(chatMessages).values([
        { conversationId: conv!.id, role: "user", content: "q" },
        { conversationId: conv!.id, role: "assistant", content: "a", sources },
      ]);

      const loaded = await tx.query.conversations.findFirst({
        where: eq(conversations.id, conv!.id),
        with: { messages: { orderBy: chatMessages.createdAt } },
      });
      expect(loaded?.messages.map((m) => m.role)).toEqual(["user", "assistant"]);
      expect(loaded?.messages[0]?.sources).toEqual([]); // default
      expect(loaded?.messages[1]?.sources).toEqual(sources);

      await tx.delete(conversations).where(eq(conversations.id, conv!.id));
      const left = await tx.select().from(chatMessages).where(eq(chatMessages.conversationId, conv!.id));
      expect(left).toHaveLength(0);
    });
  });

  it("rejects an invalid role (CHECK constraint)", async () => {
    await expect(
      rolledBack(async (tx) => {
        const [conv] = await tx.insert(conversations).values({ title: "t" }).returning();
        await tx.execute(sql`
          INSERT INTO chat_messages (id, conversation_id, role, content, sources, created_at)
          VALUES (gen_random_uuid(), ${conv!.id}, 'system', 'x', '[]', now())`);
      }),
    ).rejects.toThrow();
  });
});
