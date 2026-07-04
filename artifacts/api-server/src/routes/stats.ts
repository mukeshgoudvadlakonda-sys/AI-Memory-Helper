import { Router, type IRouter } from "express";
import { db, memoriesTable, tagsTable, memoryTagsTable } from "@workspace/db";
import { eq, and, gte, sql, count, countDistinct } from "drizzle-orm";
import { requireAuth, type AuthenticatedRequest } from "../lib/auth";

const router: IRouter = Router();

router.get("/stats", requireAuth, async (req: AuthenticatedRequest, res): Promise<void> => {
  const userId = req.user!.userId;

  const [totals] = await db
    .select({
      totalMemories: count(memoriesTable.id),
      favoriteCount: sql<number>`sum(case when ${memoriesTable.isFavorite} then 1 else 0 end)::int`,
    })
    .from(memoriesTable)
    .where(eq(memoriesTable.userId, userId));

  const [tagCountRow] = await db
    .select({ tagCount: countDistinct(tagsTable.id) })
    .from(tagsTable)
    .where(eq(tagsTable.userId, userId));

  const sevenDaysAgo = new Date();
  sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);

  const [recentRow] = await db
    .select({ recentActivity: count(memoriesTable.id) })
    .from(memoriesTable)
    .where(
      and(
        eq(memoriesTable.userId, userId),
        gte(memoriesTable.createdAt, sevenDaysAgo),
      ),
    );

  const categoryCounts = await db
    .select({
      category: memoriesTable.category,
      count: count(memoriesTable.id),
    })
    .from(memoriesTable)
    .where(eq(memoriesTable.userId, userId))
    .groupBy(memoriesTable.category);

  res.json({
    totalMemories: Number(totals.totalMemories) || 0,
    favoriteCount: Number(totals.favoriteCount) || 0,
    tagCount: Number(tagCountRow.tagCount) || 0,
    categoryCounts: categoryCounts.map((c) => ({
      category: c.category ?? null,
      count: Number(c.count),
    })),
    recentActivity: Number(recentRow.recentActivity) || 0,
  });
});

export default router;
