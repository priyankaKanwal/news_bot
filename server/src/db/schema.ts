/**
 * Drizzle schema. A 1:1 port of backend/models.py, matched against the live
 * Postgres tables (column types, nullability, index and constraint names), so
 * the existing data is used as-is, with no migration.
 */
import { randomUUID } from "node:crypto";
import { relations, sql } from "drizzle-orm";
import {
  check,
  foreignKey,
  index,
  json,
  pgTable,
  text,
  timestamp,
  uuid,
  varchar,
} from "drizzle-orm/pg-core";

/** timestamptz column; values are JS Dates (always UTC instants). */
const tstz = (name: string) => timestamp(name, { withTimezone: true, mode: "date" });

/** Shape of one entry in chat_messages.sources (see schemas/chat_schema.py). */
export interface StoredSource {
  title: string;
  publisher: string;
  published_at?: string | null;
  url?: string | null;
  score: number;
}

export const conversations = pgTable("conversations", {
  id: uuid("id").primaryKey().$defaultFn(randomUUID),
  title: varchar("title", { length: 120 }).notNull(),
  createdAt: tstz("created_at").notNull().$defaultFn(() => new Date()),
  updatedAt: tstz("updated_at")
    .notNull()
    .$defaultFn(() => new Date())
    .$onUpdateFn(() => new Date()),
});

export const chatMessages = pgTable(
  "chat_messages",
  {
    id: uuid("id").primaryKey().$defaultFn(randomUUID),
    conversationId: uuid("conversation_id").notNull(),
    role: varchar("role", { length: 20 }).notNull().$type<"user" | "assistant">(),
    content: text("content").notNull(),
    // `json` (not jsonb) to match the existing column type.
    sources: json("sources").$type<StoredSource[]>().notNull().$defaultFn(() => []),
    createdAt: tstz("created_at").notNull().$defaultFn(() => new Date()),
  },
  (t) => [
    foreignKey({
      name: "chat_messages_conversation_id_fkey",
      columns: [t.conversationId],
      foreignColumns: [conversations.id],
    }).onDelete("cascade"),
    check("ck_chat_messages_role", sql`${t.role} IN ('user', 'assistant')`),
    index("ix_chat_messages_conversation_created").on(t.conversationId, t.createdAt),
  ],
);

export const articles = pgTable(
  "articles",
  {
    articleId: varchar("article_id", { length: 36 }).primaryKey(),
    title: text("title").notNull(),
    content: text("content").notNull(),
    url: text("url").notNull(),
    publisher: varchar("publisher", { length: 255 }).notNull(),
    category: varchar("category", { length: 120 }).notNull(),
    publishedAt: tstz("published_at").notNull(),
    guid: text("guid"),
    author: varchar("author", { length: 255 }),
    imageUrl: text("image_url"),
    ingestedAt: tstz("ingested_at").notNull().$defaultFn(() => new Date()),
  },
  (t) => [index("ix_articles_published_at").on(t.publishedAt)],
);

export const conversationsRelations = relations(conversations, ({ many }) => ({
  messages: many(chatMessages),
}));

export const chatMessagesRelations = relations(chatMessages, ({ one }) => ({
  conversation: one(conversations, {
    fields: [chatMessages.conversationId],
    references: [conversations.id],
  }),
}));

export type Conversation = typeof conversations.$inferSelect;
export type NewConversation = typeof conversations.$inferInsert;
export type ChatMessage = typeof chatMessages.$inferSelect;
export type NewChatMessage = typeof chatMessages.$inferInsert;
export type Article = typeof articles.$inferSelect;
export type NewArticle = typeof articles.$inferInsert;
