import { Router, type IRouter } from "express";
import { db, memoriesTable, tagsTable, memoryTagsTable } from "@workspace/db";
import { eq, and, ilike, inArray, desc, sql, count } from "drizzle-orm";
import { requireAuth, type AuthenticatedRequest } from "../lib/auth";

const router: IRouter = Router();

async function getMemoryWithTags(memoryId: number, userId: number) {
  const [memory] = await db
    .select()
    .from(memoriesTable)
    .where(and(eq(memoriesTable.id, memoryId), eq(memoriesTable.userId, userId)))
    .limit(1);

  if (!memory) return null;

  const tagRows = await db
    .select({ name: tagsTable.name })
    .from(memoryTagsTable)
    .innerJoin(tagsTable, eq(memoryTagsTable.tagId, tagsTable.id))
    .where(eq(memoryTagsTable.memoryId, memoryId));

  return {
    ...memory,
    isFavorite: memory.isFavorite,
    category: memory.category ?? null,
    tags: tagRows.map((t) => t.name),
    createdAt: memory.createdAt.toISOString(),
    updatedAt: memory.updatedAt.toISOString(),
  };
}

async function syncTags(userId: number, memoryId: number, tagNames: string[]) {
  // Remove existing tag associations
  await db.delete(memoryTagsTable).where(eq(memoryTagsTable.memoryId, memoryId));

  if (tagNames.length === 0) return;

  // Upsert tags
  const lowerNames = tagNames.map((n) => n.toLowerCase().trim()).filter(Boolean);
  if (lowerNames.length === 0) return;

  for (const name of lowerNames) {
    await db
      .insert(tagsTable)
      .values({ userId, name })
      .onConflictDoNothing();
  }

  const existingTags = await db
    .select()
    .from(tagsTable)
    .where(and(eq(tagsTable.userId, userId), inArray(tagsTable.name, lowerNames)));

  if (existingTags.length > 0) {
    await db
      .insert(memoryTagsTable)
      .values(existingTags.map((t) => ({ memoryId, tagId: t.id })))
      .onConflictDoNothing();
  }
}

// GET /memories/recent — must come before /memories/:id
router.get("/memories/recent", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const limit = Math.min(parseInt(String(req.query.limit ?? "5"), 10) || 5, 20);

  const rows = await db
    .select()
    .from(memoriesTable)
    .where(eq(memoriesTable.userId, userId))
    .orderBy(desc(memoriesTable.createdAt))
    .limit(limit);

  const result = await Promise.all(
    rows.map(async (m) => {
      const tagRows = await db
        .select({ name: tagsTable.name })
        .from(memoryTagsTable)
        .innerJoin(tagsTable, eq(memoryTagsTable.tagId, tagsTable.id))
        .where(eq(memoryTagsTable.memoryId, m.id));
      return {
        ...m,
        isFavorite: m.isFavorite,
        category: m.category ?? null,
        tags: tagRows.map((t) => t.name),
        createdAt: m.createdAt.toISOString(),
        updatedAt: m.updatedAt.toISOString(),
      };
    }),
  );

  res.json(result);
});

// GET /memories
router.get("/memories", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const { search, tag, category, favorite } = req.query as Record<string, string | undefined>;
  const page = Math.max(parseInt(String(req.query.page ?? "1"), 10) || 1, 1);
  const limit = Math.min(parseInt(String(req.query.limit ?? "20"), 10) || 20, 100);
  const offset = (page - 1) * limit;

  // Build base conditions
  const conditions = [eq(memoriesTable.userId, userId)];

  if (search) {
    conditions.push(
      sql`(${memoriesTable.title} ILIKE ${"%" + search + "%"} OR ${memoriesTable.content} ILIKE ${"%" + search + "%"})`,
    );
  }
  if (category) {
    conditions.push(ilike(memoriesTable.category, category));
  }
  if (favorite === "true") {
    conditions.push(eq(memoriesTable.isFavorite, true));
  } else if (favorite === "false") {
    conditions.push(eq(memoriesTable.isFavorite, false));
  }

  let memoryIds: number[] | null = null;

  if (tag) {
    const tagRow = await db
      .select({ id: tagsTable.id })
      .from(tagsTable)
      .where(and(eq(tagsTable.userId, userId), ilike(tagsTable.name, tag)))
      .limit(1);

    if (tagRow.length === 0) {
      res.json({ memories: [], total: 0, page, limit, totalPages: 0 });
      return;
    }

    const taggedMemoryRows = await db
      .select({ memoryId: memoryTagsTable.memoryId })
      .from(memoryTagsTable)
      .where(eq(memoryTagsTable.tagId, tagRow[0].id));

    memoryIds = taggedMemoryRows.map((r) => r.memoryId);
    if (memoryIds.length === 0) {
      res.json({ memories: [], total: 0, page, limit, totalPages: 0 });
      return;
    }
  }

  const whereClause = memoryIds
    ? and(...conditions, inArray(memoriesTable.id, memoryIds))
    : and(...conditions);

  const [{ total }] = await db
    .select({ total: count() })
    .from(memoriesTable)
    .where(whereClause);

  const rows = await db
    .select()
    .from(memoriesTable)
    .where(whereClause)
    .orderBy(desc(memoriesTable.updatedAt))
    .limit(limit)
    .offset(offset);

  const memories = await Promise.all(
    rows.map(async (m) => {
      const tagRows = await db
        .select({ name: tagsTable.name })
        .from(memoryTagsTable)
        .innerJoin(tagsTable, eq(memoryTagsTable.tagId, tagsTable.id))
        .where(eq(memoryTagsTable.memoryId, m.id));
      return {
        ...m,
        isFavorite: m.isFavorite,
        category: m.category ?? null,
        tags: tagRows.map((t) => t.name),
        createdAt: m.createdAt.toISOString(),
        updatedAt: m.updatedAt.toISOString(),
      };
    }),
  );

  res.json({
    memories,
    total: Number(total),
    page,
    limit,
    totalPages: Math.ceil(Number(total) / limit),
  });
});

// POST /memories
router.post("/memories", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const { title, content, category, tags, isFavorite } = req.body as {
    title?: string;
    content?: string;
    category?: string;
    tags?: string[];
    isFavorite?: boolean;
  };

  if (!title || content == null) {
    res.status(400).json({ error: "title and content are required" });
    return;
  }

  const [memory] = await db
    .insert(memoriesTable)
    .values({
      userId,
      title,
      content,
      category: category ?? null,
      isFavorite: isFavorite ?? false,
    })
    .returning();

  if (tags && tags.length > 0) {
    await syncTags(userId, memory.id, tags);
  }

  const result = await getMemoryWithTags(memory.id, userId);
  res.status(201).json(result);
});

// GET /memories/:id
router.get("/memories/:id", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const rawId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
  const id = parseInt(rawId, 10);

  if (isNaN(id)) {
    res.status(400).json({ error: "Invalid id" });
    return;
  }

  const memory = await getMemoryWithTags(id, userId);
  if (!memory) {
    res.status(404).json({ error: "Memory not found" });
    return;
  }

  res.json(memory);
});

// PATCH /memories/:id
router.patch("/memories/:id", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const rawId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
  const id = parseInt(rawId, 10);

  if (isNaN(id)) {
    res.status(400).json({ error: "Invalid id" });
    return;
  }

  const { title, content, category, tags, isFavorite } = req.body as {
    title?: string;
    content?: string;
    category?: string | null;
    tags?: string[];
    isFavorite?: boolean;
  };

  const updateData: Record<string, unknown> = { updatedAt: new Date() };
  if (title !== undefined) updateData.title = title;
  if (content !== undefined) updateData.content = content;
  if ("category" in req.body) updateData.category = category ?? null;
  if (isFavorite !== undefined) updateData.isFavorite = isFavorite;

  const [updated] = await db
    .update(memoriesTable)
    .set(updateData)
    .where(and(eq(memoriesTable.id, id), eq(memoriesTable.userId, userId)))
    .returning();

  if (!updated) {
    res.status(404).json({ error: "Memory not found" });
    return;
  }

  if (tags !== undefined) {
    await syncTags(userId, id, tags);
  }

  const result = await getMemoryWithTags(id, userId);
  res.json(result);
});

// DELETE /memories/:id
router.delete("/memories/:id", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const rawId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
  const id = parseInt(rawId, 10);

  if (isNaN(id)) {
    res.status(400).json({ error: "Invalid id" });
    return;
  }

  const [deleted] = await db
    .delete(memoriesTable)
    .where(and(eq(memoriesTable.id, id), eq(memoriesTable.userId, userId)))
    .returning();

  if (!deleted) {
    res.status(404).json({ error: "Memory not found" });
    return;
  }

  res.json({ success: true });
});

// PATCH /memories/:id/favorite
router.patch("/memories/:id/favorite", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;
  const rawId = Array.isArray(req.params.id) ? req.params.id[0] : req.params.id;
  const id = parseInt(rawId, 10);

  if (isNaN(id)) {
    res.status(400).json({ error: "Invalid id" });
    return;
  }

  const [memory] = await db
    .select()
    .from(memoriesTable)
    .where(and(eq(memoriesTable.id, id), eq(memoriesTable.userId, userId)))
    .limit(1);

  if (!memory) {
    res.status(404).json({ error: "Memory not found" });
    return;
  }

  await db
    .update(memoriesTable)
    .set({ isFavorite: !memory.isFavorite, updatedAt: new Date() })
    .where(eq(memoriesTable.id, id));

  const result = await getMemoryWithTags(id, userId);
  res.json(result);
});

export default router;
