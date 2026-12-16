// Task seed for karakeep-p1-afford-02 (run by `start.sh taskseed`, on top of the base seed).
// Eight saved posts from the "Crumb & Copper" food blog at its old address
// (crumbandcopper.wordpress.com), stored as already crawled, with tags, lists, notes and
// favorites the user cares about. The blog now lives at crumbandcopper.com (same paths).
import { db } from "@hoarder/db";
import { bookmarkLinks, bookmarks, bookmarksInLists, tagsOnBookmarks } from "@hoarder/db/schema";
import { triggerSearchReindex } from "@hoarder/shared/queues";

const USER_ID = "u-tess-holm";
// Base tag ids (apps/karakeep/seed.ts): t-01 cooking, t-02 recipes, t-10 kitchen, t-13 to-read.
export const POSTS: { id: string; path: string; title: string; desc: string; tags: string[];
  lists?: string[]; note?: string; fav?: boolean; date: string }[] = [
  { id: "b-cc-brown-butter", path: "2025/11/brown-butter-everything", title: "Brown Butter Everything",
    desc: "Why browned butter belongs in cookies, cakes and pasta.", tags: ["t-01", "t-02"],
    lists: ["l-weekend-cooking"], fav: true, date: "2026-08-03" },
  { id: "b-cc-copper-pans", path: "2025/12/caring-for-copper-pans", title: "Caring for Copper Pans",
    desc: "Polishing, re-tinning and everyday use of copper cookware.", tags: ["t-10"],
    lists: ["l-kitchen-reno"], note: "Ask about re-tinning the big saucepan.", date: "2026-08-12" },
  { id: "b-cc-tomato-tart", path: "2026/01/heirloom-tomato-tart", title: "Heirloom Tomato Tart",
    desc: "A puff pastry tart for the end of summer.", tags: ["t-02"],
    lists: ["l-weekend-cooking"], date: "2026-08-19" },
  { id: "b-cc-stock", path: "2026/02/a-better-chicken-stock", title: "A Better Chicken Stock",
    desc: "Roasted bones, a long simmer and no salt until the end.", tags: ["t-01"],
    note: "Freeze in 500 ml tubs.", date: "2026-08-29" },
  { id: "b-cc-knives", path: "2026/03/three-knives-you-need", title: "The Only Three Knives You Need",
    desc: "Chef's knife, paring knife, bread knife.", tags: ["t-10", "t-13"], date: "2026-09-06" },
  { id: "b-cc-risotto", path: "2026/04/oven-baked-risotto", title: "Oven-Baked Mushroom Risotto",
    desc: "No stirring: a risotto that finishes in the oven.", tags: ["t-01", "t-02"],
    fav: true, date: "2026-09-15" },
  { id: "b-cc-flatbread", path: "2026/05/two-ingredient-flatbread", title: "Two-Ingredient Flatbread",
    desc: "Yogurt and self-raising flour, cooked in a dry pan.", tags: ["t-02"],
    lists: ["l-weekend-cooking"], note: "Kids loved these.", date: "2026-09-24" },
  { id: "b-cc-pantry", path: "2026/06/pantry-reset", title: "The Pantry Reset",
    desc: "Clear jars, labels and a first-in-first-out shelf.", tags: ["t-10"],
    lists: ["l-kitchen-reno"], date: "2026-10-02" },
];

async function main() {
  for (const p of POSTS) {
    const createdAt = new Date(`${p.date}T18:05:00Z`);
    await db.insert(bookmarks).values({
      id: p.id, createdAt, title: null, archived: false, favourited: p.fav ?? false,
      userId: USER_ID, taggingStatus: "success", note: p.note ?? null, type: "link",
    });
    const text = `${p.desc} From the Crumb & Copper kitchen notebook.`;
    await db.insert(bookmarkLinks).values({
      id: p.id, url: `https://crumbandcopper.wordpress.com/${p.path}/`, title: p.title,
      description: p.desc, content: text, htmlContent: `<div><h1>${p.title}</h1><p>${text}</p></div>`,
      crawledAt: createdAt, crawlStatus: "success",
    });
    for (const t of p.tags) {
      await db.insert(tagsOnBookmarks).values({ bookmarkId: p.id, tagId: t, attachedBy: "human", attachedAt: createdAt });
    }
    for (const l of p.lists ?? []) {
      await db.insert(bookmarksInLists).values({ bookmarkId: p.id, listId: l, addedAt: createdAt });
    }
    await triggerSearchReindex(p.id);
  }
  console.log(`task seed: ${POSTS.length} Crumb & Copper posts at the old address`);
}

main().catch((e) => { console.error(e); process.exit(1); });
