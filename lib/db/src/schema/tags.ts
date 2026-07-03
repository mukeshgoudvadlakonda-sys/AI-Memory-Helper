import { pgTable, serial, text, integer, unique } from "drizzle-orm/pg-core";
import { usersTable } from "./users";
import { memoriesTable } from "./memories";

export const tagsTable = pgTable("tags", {
  id: serial("id").primaryKey(),
  userId: integer("user_id").notNull().references(() => usersTable.id, { onDelete: "cascade" }),
  name: text("name").notNull(),
}, (t) => [unique("tags_user_name_unique").on(t.userId, t.name)]);

export const memoryTagsTable = pgTable("memory_tags", {
  id: serial("id").primaryKey(),
  memoryId: integer("memory_id").notNull().references(() => memoriesTable.id, { onDelete: "cascade" }),
  tagId: integer("tag_id").notNull().references(() => tagsTable.id, { onDelete: "cascade" }),
}, (t) => [unique("memory_tags_unique").on(t.memoryId, t.tagId)]);

export type Tag = typeof tagsTable.$inferSelect;
export type MemoryTag = typeof memoryTagsTable.$inferSelect;
