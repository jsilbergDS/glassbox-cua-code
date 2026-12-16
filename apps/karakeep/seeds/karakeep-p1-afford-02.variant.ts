// Variant seed for karakeep-p1-afford-02 (checked by task validation): four saved posts
// from the "Hollow Oak" garden blog at its old address (hollowoakgarden.blogspot.com); the blog now
// lives at hollowoak.garden (same paths).
import { db } from "@hoarder/db";
import { bookmarkLinks, bookmarks, bookmarksInLists, tagsOnBookmarks } from "@hoarder/db/schema";
import { triggerSearchReindex } from "@hoarder/shared/queues";

const USER_ID = "u-tess-holm";
// Base tag ids: t-09 diy, t-11 hiking, t-13 to-read.
const POSTS = [
  { id: "b-ho-raised-beds", path: "2026/03/building-raised-beds", title: "Building Raised Beds from Larch",
    desc: "Cutting list and screws for four 1.2 m beds.", tags: ["t-09"], note: "Larch from the yard on Rua Nova.", fav: true, date: "2026-08-07" },
  { id: "b-ho-compost", path: "2026/04/hot-composting", title: "Hot Composting in 18 Days",
    desc: "The Berkeley method, turned every other day.", tags: ["t-09", "t-13"], date: "2026-08-23" },
  { id: "b-ho-tomatoes", path: "2026/05/tomato-cordons", title: "Growing Tomatoes as Cordons",
    desc: "Pinching out side shoots and stopping the plant.", tags: ["t-13"], lists: ["l-weekend-cooking"], date: "2026-09-09" },
  { id: "b-ho-wildflowers", path: "2026/06/wildflower-meadow", title: "Turning a Lawn into a Wildflower Meadow",
    desc: "Yellow rattle, scarifying and a late cut.", tags: ["t-11"], date: "2026-09-28" },
];

async function main() {
  for (const p of POSTS) {
    const createdAt = new Date(`${p.date}T07:40:00Z`);
    await db.insert(bookmarks).values({
      id: p.id, createdAt, title: null, archived: false, favourited: p.fav ?? false,
      userId: USER_ID, taggingStatus: "success", note: p.note ?? null, type: "link",
    });
    const text = `${p.desc} Notes from the Hollow Oak allotment.`;
    await db.insert(bookmarkLinks).values({
      id: p.id, url: `https://hollowoakgarden.blogspot.com/${p.path}.html`, title: p.title,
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
  console.log(`variant seed: ${POSTS.length} Hollow Oak posts at the old address`);
}

main().catch((e) => { console.error(e); process.exit(1); });
