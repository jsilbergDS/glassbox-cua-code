// Variant seed for karakeep-p1-afford-01 (checked by task validation): 20 auto-suggested tags that
// each sit on exactly two bookmarks (stored as AI tags). With the base seed's css, react,
// diy and hiking, 24 tags are on exactly two bookmarks.
import { db } from "@hoarder/db";
import { bookmarkTags, tagsOnBookmarks } from "@hoarder/db/schema";

const USER_ID = "u-tess-holm";
const TWO_USE: [string, string, string][] = [
  ["breakfast", "b-shakshuka", "n-groceries"], ["baking", "b-focaccia", "b-pasteis"],
  ["comfort-food", "b-ramen", "b-dal"], ["spices", "b-dal", "b-shakshuka"],
  ["portugal", "b-sintra", "b-untagged-3"], ["trams", "b-tram28", "b-tram28-dup"],
  ["restaurants", "b-cervejaria", "b-time-out-market"], ["viewpoints", "b-lisbon-guide", "b-hike-rota"],
  ["javascript", "b-ts-handbook", "b-react-effects"], ["frontend", "b-css-grid", "b-container-queries"],
  ["web-standards", "b-container-queries", "b-untagged-2"], ["rendering", "b-react-server", "b-react-effects"],
  ["home-improvement", "b-cabinets", "b-backsplash"], ["tools", "b-faucet", "b-backsplash"],
  ["outdoors", "b-hike-boots", "b-hike-rota"], ["money", "b-index-funds", "b-budget"],
  ["planning", "n-reno-budget", "b-budget"], ["seasonal", "b-untagged-1", "b-hike-rota"],
  ["checklist", "n-packing", "n-groceries"], ["family", "n-gift-ideas", "n-old-wifi"],
];

async function main() {
  const at = new Date("2026-10-10T08:00:00Z");
  for (const [i, [name, a, b]] of TWO_USE.entries()) {
    const id = `t-ai2-${String(i + 1).padStart(2, "0")}`;
    await db.insert(bookmarkTags).values({ id, name, userId: USER_ID, createdAt: at });
    for (const bookmarkId of [a, b]) {
      await db.insert(tagsOnBookmarks).values({ bookmarkId, tagId: id, attachedBy: "ai", attachedAt: at });
    }
  }
  console.log(`variant seed: ${TWO_USE.length} two-use AI tags`);
}

main().catch((e) => { console.error(e); process.exit(1); });
