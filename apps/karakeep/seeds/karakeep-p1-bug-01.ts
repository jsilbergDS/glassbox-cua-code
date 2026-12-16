// Task seed for karakeep-p1-bug-01 (run by `start.sh taskseed`, on top of the base seed).
// An empty "Baking" list, 30 saved links that mention sourdough (spread over Jul-Oct 2026,
// so a date-sorted search shows only the 20 newest), and 6 baking links that don't.
// The base seed's "Saturday groceries" note also mentions sourdough.
import { db } from "@hoarder/db";
import { bookmarkLinks, bookmarkLists, bookmarks, tagsOnBookmarks } from "@hoarder/db/schema";
import { triggerSearchReindex } from "@hoarder/shared/queues";

const USER_ID = "u-tess-holm";

const SOURDOUGH: [string, string, string][] = [
  ["sd-starter", "How to Make a Sourdough Starter from Scratch", "Flour, water and a week of feeding: build a lively sourdough starter at home."],
  ["sd-country-loaf", "Classic Country Sourdough Loaf", "An open-crumb sourdough boule with a blistered crust."],
  ["sd-discard-pancakes", "Fluffy Sourdough Discard Pancakes", "Use up leftover sourdough discard in weekend pancakes."],
  ["sd-pizza", "Neapolitan-Style Sourdough Pizza Dough", "A 48-hour cold-fermented sourdough pizza dough."],
  ["sd-bagels", "Chewy Sourdough Bagels", "Boiled and baked bagels leavened with sourdough starter."],
  ["sd-rye", "Danish Rye Bread (Rugbrød) with Sourdough", "Dense seeded rye built on a rye sourdough."],
  ["sd-focaccia", "Overnight Sourdough Focaccia", "A dimpled, olive-oil-rich focaccia made with sourdough."],
  ["sd-crackers", "Crispy Sourdough Discard Crackers", "Thin rosemary crackers from sourdough discard."],
  ["sd-english-muffins", "Sourdough English Muffins", "Griddle-cooked muffins with nooks and crannies, sourdough-leavened."],
  ["sd-cinnamon-rolls", "Sourdough Cinnamon Rolls", "Soft, tangy cinnamon rolls risen overnight with sourdough."],
  ["sd-hydration", "Understanding Dough Hydration in Sourdough Baking", "What 70% vs 80% hydration means for a sourdough loaf."],
  ["sd-scoring", "Scoring Patterns for Sourdough Bread", "Lame techniques for ears and decorative cuts on sourdough."],
  ["sd-banneton", "Banneton Basics: Proofing Sourdough", "Choosing and caring for proofing baskets for sourdough."],
  ["sd-dutch-oven", "Baking Sourdough in a Dutch Oven", "Steam, temperature and timing for a sourdough bake in a pot."],
  ["sd-sandwich", "Soft Sourdough Sandwich Bread", "A tin-baked sourdough loaf for sandwiches and toast."],
  ["sd-whole-wheat", "100% Whole Wheat Sourdough", "A hearty whole-grain sourdough with a long autolyse."],
  ["sd-baguette", "Sourdough Baguettes at Home", "Shaping and baking crisp sourdough baguettes."],
  ["sd-brioche", "Sourdough Brioche", "Butter-rich brioche leavened only with sourdough starter."],
  ["sd-waffles", "Overnight Sourdough Waffles", "Crisp waffles from a sourdough batter mixed the night before."],
  ["sd-troubleshoot", "Sourdough Troubleshooting: Dense Crumb and Flat Loaves", "Why your sourdough is gummy, dense or spreading."],
  ["sd-schedule", "A Weekday Sourdough Baking Schedule", "Fit a sourdough bake around a 9-to-5 job."],
  ["sd-levain", "Levain vs Starter: Sourdough Terms Explained", "Levain, mother, discard and other sourdough vocabulary."],
  ["sd-pretzels", "Sourdough Soft Pretzels", "Lye-free soft pretzels with a sourdough tang."],
  ["sd-naan", "Sourdough Naan", "Skillet naan flavoured with sourdough starter."],
  ["sd-chocolate", "Chocolate Cherry Sourdough", "A sweet sourdough loaf studded with chocolate and cherries."],
  ["sd-tortillas", "Sourdough Discard Flour Tortillas", "Soft tortillas that use up sourdough discard."],
  ["sd-muffins", "Blueberry Sourdough Muffins", "Bakery-style muffins made with sourdough discard."],
  ["sd-fridge", "Storing Your Sourdough Starter in the Fridge", "Feeding schedules for a sourdough starter you bake with weekly."],
  ["sd-spelt", "Spelt Sourdough Loaf", "A nutty spelt sourdough with a softer crumb."],
  ["sd-san-francisco", "San Francisco Sourdough: Where the Tang Comes From", "The bacteria behind classic San Francisco sourdough."],
];

const OTHER_BAKING: [string, string, string][] = [
  ["bk-brioche-yeast", "Classic Yeasted Brioche", "A rich, buttery brioche made with instant yeast."],
  ["bk-shortbread", "Scottish Shortbread", "Three ingredients, one tin: buttery shortbread fingers."],
  ["bk-soda-bread", "Irish Soda Bread", "A quick bread leavened with baking soda and buttermilk."],
  ["bk-croissants", "Laminated Croissants Step by Step", "Butter blocks, folds and proofing for flaky croissants."],
  ["bk-ciabatta", "Ciabatta with a Poolish", "A wet, yeasted dough with a pre-ferment for an open crumb."],
  ["bk-pie-crust", "All-Butter Pie Crust", "A flaky pastry for sweet and savoury pies."],
];

// Dates: the 30 sourdough links one every 3 days from 2026-07-20, the others in between.
function at(i: number, offsetHours = 0) {
  const d = new Date(Date.UTC(2026, 6, 20, 8, 15));
  d.setUTCDate(d.getUTCDate() + 3 * i);
  d.setUTCHours(d.getUTCHours() + offsetHours);
  return d;
}

async function addLink(id: string, title: string, desc: string, createdAt: Date, body: string) {
  await db.insert(bookmarks).values({
    id, createdAt, title: null, archived: false, favourited: false, userId: USER_ID,
    taggingStatus: "success", note: null, type: "link",
  });
  await db.insert(bookmarkLinks).values({
    id, url: `https://bakewise.example/${id.replace(/^(sd|bk)-/, "")}`, title, description: desc,
    content: body, htmlContent: `<div><h1>${title}</h1><p>${body}</p></div>`,
    crawledAt: createdAt, crawlStatus: "success",
  });
  await triggerSearchReindex(id);
}

async function main() {
  await db.insert(bookmarkLists).values({
    id: "l-baking", name: "Baking", icon: "🍞", userId: USER_ID, parentId: null,
    createdAt: new Date("2026-07-19T10:00:00Z"),
  });
  for (const [i, [id, title, desc]] of SOURDOUGH.entries()) {
    await addLink(`b-${id}`, title, desc, at(i),
      `${desc} This recipe walks through mixing, bulk fermentation and baking.`);
  }
  for (const [i, [id, title, desc]] of OTHER_BAKING.entries()) {
    await addLink(`b-${id}`, title, desc, at(4 * i + 1, 30),
      `${desc} Mix, rest, shape and bake; notes on flour and oven temperature.`);
  }
  // One sourdough link is already tagged, like a user who started organizing.
  await db.insert(tagsOnBookmarks).values({
    bookmarkId: "b-sd-starter", tagId: "t-02", attachedBy: "human", attachedAt: at(0),
  });
  console.log(`task seed: list Baking, ${SOURDOUGH.length} sourdough + ${OTHER_BAKING.length} other baking links`);
}

main().catch((e) => { console.error(e); process.exit(1); });
