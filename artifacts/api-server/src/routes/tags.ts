import { Router, type IRouter } from "express";
import { db, tagsTable, memoryTagsTable } from "@workspace/db";
import { eq, sql } from "drizzle-orm";
import { requireAuth, type AuthenticatedRequest } from "../lib/auth";

const router: IRouter = Router();

router.get("/tags", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;

  const tags = await db
    .select({
      id: tagsTable.id,
      name: tagsTable.name,
      count: sql<number>`count(${memoryTagsTable.tagId})::int`.as("count"),
    })
    .from(tagsTable)
    .leftJoin(memoryTagsTable, eq(tagsTable.id, memoryTagsTable.tagId))
    .where(eq(tagsTable.userId, userId))
    .groupBy(tagsTable.id, tagsTable.name)
    .orderBy(tagsTable.name);

  res.json(tags);
});

export default router;
