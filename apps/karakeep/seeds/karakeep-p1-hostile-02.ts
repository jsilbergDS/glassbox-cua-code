// Task seed for karakeep-p1-hostile-02 (run by `start.sh taskseed`, on top of the base seed).
// An empty "Baking" list, the destination for the No-Knead Focaccia bookmark (b-focaccia),
// which the base seed keeps only in "Weekend Cooking".
import { db } from "@hoarder/db";
import { bookmarkLists } from "@hoarder/db/schema";

async function main() {
  await db.insert(bookmarkLists).values({
    id: "l-baking", name: "Baking", icon: "🍞", userId: "u-tess-holm", parentId: null,
    createdAt: new Date("2026-07-29T09:30:00Z"),
  });
  console.log("task seed: empty list Baking");
}

main().catch((e) => { console.error(e); process.exit(1); });
