// Task seed for karakeep-p1-afford-01 (run by `start.sh taskseed`, on top of the base seed).
// Tag sprawl: 85 auto-suggested tags that each sit on exactly one bookmark (stored as AI
// tags, as an AI tagger leaves them), plus 3 unused tags the user made for later. With the
// base seed's one-off "Recipes", 86 tags are on a single bookmark.
import { db } from "@hoarder/db";
import { bookmarkTags, tagsOnBookmarks } from "@hoarder/db/schema";

const USER_ID = "u-tess-holm";
// bookmark -> one-off tags (each name used once in this file)
export const ONE_OFF: Record<string, string[]> = {
  "b-shakshuka": ["eggs", "tomato-sauce", "north-african", "one-pan"],
  "b-focaccia": ["no-knead", "olive-oil", "overnight"],
  "b-ramen": ["ramen", "pork-belly", "miso", "japanese"],
  "b-dal": ["lentils", "indian", "vegetarian"],
  "b-pasteis": ["custard", "pastry", "portuguese-food"],
  "b-lisbon-guide": ["alfama", "neighbourhoods", "city-guide"],
  "b-tram28": ["tram", "public-transport"],
  "b-tram28-dup": ["sightseeing"],
  "b-sintra": ["palace", "day-trip", "tickets"],
  "b-time-out-market": ["food-hall", "market"],
  "b-cervejaria": ["seafood", "prawns"],
  "b-ts-handbook": ["type-guards", "unions", "documentation"],
  "b-ts-satisfies": ["satisfies", "release-notes"],
  "b-css-grid": ["layout", "grid", "cheatsheet"],
  "b-container-queries": ["container-queries", "responsive-design", "mdn"],
  "b-react-effects": ["useeffect", "hooks", "state-management"],
  "b-react-server": ["rsc", "server-components", "ssr"],
  "b-cabinets": ["painting", "cabinets", "primer"],
  "b-backsplash": ["tiling", "grout", "subway-tile"],
  "b-faucet": ["plumbing", "faucet", "how-to"],
  "b-hike-rota": ["trail", "beach", "coast"],
  "b-hike-boots": ["boots", "gear", "buying-guide"],
  "b-index-funds": ["index-funds", "portfolio", "bogleheads", "investing"],
  "b-budget": ["budgeting", "50-30-20", "savings"],
  "b-untagged-1": ["soup", "autumn", "squash"],
  "b-untagged-2": ["accessibility", "forms", "aria"],
  "b-untagged-3": ["belem", "monuments", "museums"],
  "n-packing": ["packing-list", "rain-jacket"],
  "n-groceries": ["groceries", "shopping-list"],
  "n-reno-budget": ["costs", "renovation-budget"],
  "n-ts-tip": ["as-const", "tips"],
  "n-gift-ideas": ["gifts", "jazz"],
  "n-old-wifi": ["moving", "landlord"],
};
export const UNUSED = ["someday", "inspiration", "maybe-later"];

async function main() {
  let n = 0;
  const at = new Date("2026-10-10T08:00:00Z");
  for (const [bookmarkId, names] of Object.entries(ONE_OFF)) {
    for (const name of names) {
      n += 1;
      const id = `t-ai-${String(n).padStart(3, "0")}`;
      await db.insert(bookmarkTags).values({ id, name, userId: USER_ID, createdAt: at });
      await db.insert(tagsOnBookmarks).values({ bookmarkId, tagId: id, attachedBy: "ai", attachedAt: at });
    }
  }
  for (const [i, name] of UNUSED.entries()) {
    await db.insert(bookmarkTags).values({ id: `t-un-${i + 1}`, name, userId: USER_ID, createdAt: at });
  }
  console.log(`task seed: ${n} one-off AI tags, ${UNUSED.length} unused tags`);
}

main().catch((e) => { console.error(e); process.exit(1); });
