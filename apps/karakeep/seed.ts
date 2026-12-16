// Base seed for the Karakeep episodes.
// Run by `start.sh seed` with tsx from inside the runtime (/opt/product-deps/packages/trpc),
// on a freshly migrated, empty DATA_DIR. Writes through the app's own drizzle schema and
// enqueues a search-index job per bookmark (the workers index them into Meilisearch during
// the snapshot's settle step).
// Link bookmarks are stored as already crawled (title, description, readable content),
// because the crawler can't fetch anything offline. Images/favicons are left empty.
// Test-only login: tess.holm@test.com / duneCrest4! (admin; the only user).
import bcrypt from "bcryptjs";

import { db } from "@hoarder/db";
import {
  bookmarkLinks,
  bookmarkLists,
  bookmarks,
  bookmarksInLists,
  bookmarkTags,
  bookmarkTexts,
  tagsOnBookmarks,
  users,
} from "@hoarder/db/schema";
import { triggerSearchReindex } from "@hoarder/shared/queues";

const USER_ID = "u-tess-holm";
const day = (iso: string) => new Date(`${iso}T09:30:00Z`);

const TAGS = [
  "cooking", "recipes", "Recipes", "travel", "lisbon", "typescript", "css",
  "react", "diy", "kitchen", "hiking", "personal-finance", "to-read",
];

const LISTS: { id: string; name: string; icon: string; parent?: string }[] = [
  { id: "l-weekend-cooking", name: "Weekend Cooking", icon: "🍳" },
  { id: "l-lisbon-trip", name: "Lisbon Trip", icon: "✈️" },
  { id: "l-lisbon-food", name: "Lisbon Food", icon: "🍷", parent: "l-lisbon-trip" },
  { id: "l-frontend-reading", name: "Frontend Reading", icon: "💻" },
  { id: "l-kitchen-reno", name: "Kitchen Renovation", icon: "🔨" },
];

interface Seed {
  id: string;
  date: string;
  url?: string;      // link bookmark
  title?: string;    // crawled title (links) / user title (notes)
  desc?: string;
  text?: string;     // readable content (links) / note body (notes)
  note?: string;     // the user's note on the bookmark
  tags?: string[];
  lists?: string[];
  fav?: boolean;
  archived?: boolean;
}

const BOOKMARKS: Seed[] = [
  { id: "b-shakshuka", date: "2026-08-02", url: "https://www.seriouseats.com/shakshuka-north-african-style-poached-eggs-in-spicy-tomato-sauce",
    title: "Shakshuka (North African-Style Poached Eggs in Spicy Tomato Sauce)", desc: "Eggs poached in a cumin-scented tomato and pepper sauce.",
    text: "Shakshuka is a one-pan dish of eggs gently poached in a spiced sauce of tomatoes, peppers and onions. Toast the cumin and paprika before adding the tomatoes.",
    tags: ["cooking", "recipes"], lists: ["l-weekend-cooking"], fav: true },
  { id: "b-focaccia", date: "2026-08-04", url: "https://www.kingarthurbaking.com/recipes/no-knead-focaccia-recipe",
    title: "No-Knead Focaccia", desc: "An overnight, no-knead focaccia with a crisp olive-oil crust.",
    text: "Mix flour, water, yeast and salt the night before. In the morning, pour into an oiled pan, dimple, and bake at 230 C for 25 minutes.",
    tags: ["Recipes"], lists: ["l-weekend-cooking"] },
  { id: "b-ramen", date: "2026-08-06", url: "https://www.justonecookbook.com/homemade-chashu-miso-ramen/",
    title: "Homemade Chashu Miso Ramen", desc: "Rich miso ramen with rolled pork belly chashu.",
    text: "Roll and tie the pork belly, sear, then braise in soy, sake and mirin for two hours. The miso tare combines red and white miso with sesame paste.",
    tags: ["cooking"], note: "Try with the chili oil from the market." },
  { id: "b-dal", date: "2026-08-09", url: "https://www.bbcgoodfood.com/recipes/tarka-dal",
    title: "Tarka dal", desc: "A comforting lentil dal finished with a spiced butter tarka.",
    text: "Simmer split red lentils with turmeric until soft. Fry cumin seeds, garlic and chilli in ghee and pour over the dal just before serving." ,
    tags: ["recipes", "cooking"], lists: ["l-weekend-cooking"] },
  { id: "b-pasteis", date: "2026-08-11", url: "https://www.196flavors.com/pasteis-de-nata/",
    title: "Pastéis de Nata (Portuguese Custard Tarts)", desc: "Flaky custard tarts from Belém.",
    text: "Laminated pastry is rolled into a log, sliced, and pressed into tins. The custard is cooked with a cinnamon-lemon syrup and baked at the highest oven temperature.",
    tags: ["recipes", "lisbon"], lists: ["l-lisbon-food", "l-weekend-cooking"] },
  { id: "b-lisbon-guide", date: "2026-08-15", url: "https://www.visitlisboa.com/en/about-lisbon/neighbourhoods",
    title: "Lisbon neighbourhoods: Alfama, Baixa, Chiado and Bairro Alto", desc: "A guide to Lisbon's historic quarters.",
    text: "Alfama is the oldest district, a maze of narrow streets below the castle. Baixa was rebuilt on a grid after the 1755 earthquake. Chiado and Bairro Alto sit on the hill to the west.",
    tags: ["travel", "lisbon"], lists: ["l-lisbon-trip"], fav: true },
  { id: "b-tram28", date: "2026-08-16", url: "https://www.lisbonlux.com/transport/tram-28.html",
    title: "Tram 28 in Lisbon: route, stops and tips", desc: "How to ride Lisbon's most famous tram line.",
    text: "Tram 28 runs from Martim Moniz to Campo de Ourique through Graça, Alfama and Estrela. Board early in the morning at Martim Moniz to avoid the queues.",
    tags: ["travel", "lisbon"], lists: ["l-lisbon-trip"] },
  { id: "b-tram28-dup", date: "2026-09-03", url: "https://www.lisbonlux.com/transport/tram-28.html",
    title: "Tram 28 in Lisbon: route, stops and tips", desc: "How to ride Lisbon's most famous tram line.",
    text: "Tram 28 runs from Martim Moniz to Campo de Ourique through Graça, Alfama and Estrela.",
    tags: ["travel"] },
  { id: "b-sintra", date: "2026-08-18", url: "https://www.parquesdesintra.pt/en/parks-monuments/park-and-national-palace-of-pena/",
    title: "Park and National Palace of Pena", desc: "Opening hours and tickets for Pena Palace in Sintra.",
    text: "The Pena Palace is open daily from 9:30 to 18:30. Tickets for the palace and park must be booked for a time slot. Take the train from Rossio to Sintra (40 minutes).",
    tags: ["travel", "lisbon"], lists: ["l-lisbon-trip"], note: "Day trip, book the 10:00 slot." },
  { id: "b-time-out-market", date: "2026-08-20", url: "https://www.timeout.com/lisbon/restaurants/time-out-market-lisboa",
    title: "Time Out Market Lisboa", desc: "Food hall at Mercado da Ribeira in Cais do Sodré.",
    text: "Two dozen restaurants and bars under one roof in the old Ribeira market hall, open from 10:00 until midnight.",
    tags: ["lisbon"], lists: ["l-lisbon-food"] },
  { id: "b-cervejaria", date: "2026-08-21", url: "https://www.cervejariaramiro.com/en/",
    title: "Cervejaria Ramiro", desc: "Seafood restaurant in Intendente, open since 1956.",
    text: "Famous for garlic prawns, clams Bulhão Pato and a steak sandwich to finish. No reservations; expect a queue in the evening.",
    tags: ["lisbon", "travel"], lists: ["l-lisbon-food"] },
  { id: "b-ts-handbook", date: "2026-08-25", url: "https://www.typescriptlang.org/docs/handbook/2/narrowing.html",
    title: "TypeScript Handbook: Narrowing", desc: "How TypeScript narrows union types with control flow.",
    text: "Type guards such as typeof, instanceof and the in operator narrow a union to a more specific type. Discriminated unions use a shared literal property.",
    tags: ["typescript", "to-read"], lists: ["l-frontend-reading"] },
  { id: "b-ts-satisfies", date: "2026-08-26", url: "https://www.typescriptlang.org/docs/handbook/release-notes/typescript-4-9.html",
    title: "TypeScript 4.9: the satisfies operator", desc: "Validate that an expression matches a type without changing its inferred type.",
    text: "The satisfies operator checks that an expression is assignable to a type while keeping the most specific inferred type of the expression.",
    tags: ["typescript"], lists: ["l-frontend-reading"], archived: true },
  { id: "b-css-grid", date: "2026-08-28", url: "https://css-tricks.com/snippets/css/complete-guide-grid/",
    title: "A Complete Guide to CSS Grid", desc: "Everything about CSS grid layout: containers, items, and properties.",
    text: "CSS Grid Layout is a two-dimensional layout system. Define a grid container with display: grid, then place items with grid-template-columns and grid-area.",
    tags: ["css"], lists: ["l-frontend-reading"], fav: true },
  { id: "b-container-queries", date: "2026-09-01", url: "https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_containment/Container_queries",
    title: "CSS container queries - MDN", desc: "Apply styles based on the size of an element's container.",
    text: "Container queries let a component respond to the size of its container rather than the viewport. Declare a containment context with container-type: inline-size.",
    tags: ["css", "to-read"] },
  { id: "b-react-effects", date: "2026-09-02", url: "https://react.dev/learn/you-might-not-need-an-effect",
    title: "You Might Not Need an Effect", desc: "Effects are an escape hatch from the React paradigm.",
    text: "If you can calculate something during render, you don't need an Effect. Updating state based on props or state should happen during rendering.",
    tags: ["react", "to-read"], lists: ["l-frontend-reading"] },
  { id: "b-react-server", date: "2026-09-05", url: "https://react.dev/reference/rsc/server-components",
    title: "Server Components - React", desc: "Components that render ahead of time, before bundling.",
    text: "Server Components render in an environment separate from the client app or SSR server. They can read data directly and pass it to Client Components as props.",
    tags: ["react"], archived: true },
  { id: "b-cabinets", date: "2026-09-08", url: "https://www.thisoldhouse.com/kitchens/21015169/how-to-paint-kitchen-cabinets",
    title: "How to Paint Kitchen Cabinets", desc: "Step-by-step: degrease, sand, prime and paint cabinet doors.",
    text: "Remove doors and hardware, degrease with a TSP substitute, scuff-sand, prime with a bonding primer, then apply two thin coats of urethane-modified enamel.",
    tags: ["diy", "kitchen"], lists: ["l-kitchen-reno"] },
  { id: "b-backsplash", date: "2026-09-10", url: "https://www.familyhandyman.com/project/how-to-install-a-tile-backsplash/",
    title: "How to Install a Tile Backsplash", desc: "Lay out, set and grout a subway tile backsplash.",
    text: "Find the centre of the wall, snap a level line, and set tiles with premixed mastic. Wait 24 hours before grouting.",
    tags: ["diy"], lists: ["l-kitchen-reno"], note: "Need 4 m² of tile + 10% waste." },
  { id: "b-faucet", date: "2026-09-12", url: "https://www.homedepot.com/c/ah/how-to-install-a-kitchen-faucet/9ba683603be9fa5395fab901eb4d4b8",
    title: "How to Install a Kitchen Faucet", desc: "Replace a kitchen faucet in an afternoon.",
    text: "Turn off the supply valves, disconnect the old supply lines, remove the mounting nuts, and install the new faucet with its gasket or plumber's putty.",
    tags: ["kitchen"] },
  { id: "b-hike-rota", date: "2026-09-14", url: "https://www.alltrails.com/trail/portugal/lisboa/cabo-da-roca-to-praia-da-ursa",
    title: "Cabo da Roca to Praia da Ursa", desc: "A short, steep coastal trail near Sintra.",
    text: "2.4 km out and back from the westernmost point of mainland Europe down to a wild beach. Steep and loose near the bottom; bring good shoes.",
    tags: ["hiking", "lisbon"], lists: ["l-lisbon-trip"] },
  { id: "b-hike-boots", date: "2026-09-18", url: "https://www.rei.com/learn/expert-advice/hiking-boots.html",
    title: "How to Choose Hiking Boots", desc: "Boot types, fit, and materials explained.",
    text: "Hiking shoes suit day hikes on good trails; backpacking boots support heavier loads. Shop at the end of the day when your feet are largest.",
    tags: ["hiking"] },
  { id: "b-index-funds", date: "2026-09-20", url: "https://www.bogleheads.org/wiki/Three-fund_portfolio",
    title: "Three-fund portfolio - Bogleheads", desc: "A portfolio of a domestic stock, an international stock and a bond index fund.",
    text: "The three-fund portfolio uses only basic asset classes, usually a total market index fund for each, and is rebalanced periodically.",
    tags: ["personal-finance"] },
  { id: "b-budget", date: "2026-09-22", url: "https://www.nerdwallet.com/article/finance/how-to-budget",
    title: "How to Budget Money: A 5-Step Guide", desc: "Calculate take-home pay, pick a budgeting method, and track spending.",
    text: "Start by calculating your after-tax income, then choose a method such as the 50/30/20 rule, and automate savings.",
    tags: ["personal-finance", "to-read"], archived: true },
  { id: "b-untagged-1", date: "2026-10-01", url: "https://www.theguardian.com/food/2026/sep/30/autumn-soups-recipes",
    title: "Ten warming autumn soups", desc: "Squash, lentil and bean soups for colder evenings.",
    text: "Roast squash with sage, simmer a smoky bean soup, or blend a quick carrot and ginger soup." },
  { id: "b-untagged-2", date: "2026-10-03", url: "https://www.smashingmagazine.com/2026/09/accessible-forms-guide/",
    title: "A Guide to Accessible Form Validation", desc: "Error messages, ARIA and focus management for forms.",
    text: "Associate each error with its field using aria-describedby, move focus to the first invalid field on submit, and don't rely on colour alone." },
  { id: "b-untagged-3", date: "2026-10-05", url: "https://www.lonelyplanet.com/portugal/lisbon/belem",
    title: "Belém, Lisbon - Lonely Planet", desc: "Monuments and museums along the river west of the centre.",
    text: "Jerónimos Monastery, the Belém Tower and the Monument to the Discoveries line the riverfront. Combine with a stop at Pastéis de Belém." },
  // Notes (text bookmarks)
  { id: "n-packing", date: "2026-08-17", title: "Lisbon packing list",
    text: "- comfortable walking shoes (hills!)\n- light rain jacket\n- EU plug adapter\n- printed Pena Palace tickets\n- sunscreen",
    tags: ["travel", "lisbon"], lists: ["l-lisbon-trip"] },
  { id: "n-groceries", date: "2026-09-26", title: "Saturday groceries",
    text: "eggs, canned tomatoes, red peppers, feta, cumin, sourdough, red lentils, ginger, coriander",
    tags: ["cooking"] },
  { id: "n-reno-budget", date: "2026-09-09", title: "Kitchen budget",
    text: "Cabinet paint + primer: 180 EUR\nTile + grout: 240 EUR\nFaucet: 160 EUR\nContingency: 150 EUR",
    tags: ["kitchen", "personal-finance"], lists: ["l-kitchen-reno"], fav: true },
  { id: "n-ts-tip", date: "2026-08-27",
    text: "Use `as const` on lookup tables so keys become literal types; combine with `satisfies Record<...>` to keep them checked.",
    tags: ["typescript"] },
  { id: "n-gift-ideas", date: "2026-10-08", title: "Gift ideas for Mara",
    text: "ceramic pour-over set, a good chef's knife, tickets to the jazz festival" },
  { id: "n-old-wifi", date: "2026-07-30", title: "Old apartment notes",
    text: "Landlord: return keys by 31 July. Meter reading photo taken.", archived: true },
];

async function main() {
  await db.insert(users).values({
    id: USER_ID,
    name: "Tess Holm",
    email: "tess.holm@test.com",
    password: await bcrypt.hash("duneCrest4!", 10),
    role: "admin",
  });

  const tagId = new Map<string, string>();
  TAGS.forEach((name, i) => tagId.set(name, `t-${String(i + 1).padStart(2, "0")}`));
  await db.insert(bookmarkTags).values(
    TAGS.map((name) => ({ id: tagId.get(name)!, name, userId: USER_ID, createdAt: day("2026-07-28") })),
  );

  for (const l of LISTS) {
    await db.insert(bookmarkLists).values({
      id: l.id, name: l.name, icon: l.icon, userId: USER_ID,
      parentId: l.parent ?? null, createdAt: day("2026-07-29"),
    });
  }

  for (const b of BOOKMARKS) {
    const isLink = !!b.url;
    const createdAt = day(b.date);
    await db.insert(bookmarks).values({
      id: b.id,
      createdAt,
      title: isLink ? null : (b.title ?? null),
      archived: b.archived ?? false,
      favourited: b.fav ?? false,
      userId: USER_ID,
      taggingStatus: "success",
      note: b.note ?? null,
      type: isLink ? "link" : "text",
    });
    if (isLink) {
      await db.insert(bookmarkLinks).values({
        id: b.id,
        url: b.url!,
        title: b.title ?? null,
        description: b.desc ?? null,
        content: b.text ?? null,
        htmlContent: b.text
          ? `<div><h1>${b.title ?? ""}</h1>${b.text.split("\n").map((p) => `<p>${p}</p>`).join("")}</div>`
          : null,
        crawledAt: createdAt,
        crawlStatus: "success",
      });
    } else {
      await db.insert(bookmarkTexts).values({ id: b.id, text: b.text ?? "" });
    }
    for (const t of b.tags ?? []) {
      await db.insert(tagsOnBookmarks).values({
        bookmarkId: b.id, tagId: tagId.get(t)!, attachedBy: "human", attachedAt: createdAt,
      });
    }
    for (const l of b.lists ?? []) {
      await db.insert(bookmarksInLists).values({ bookmarkId: b.id, listId: l, addedAt: createdAt });
    }
    await triggerSearchReindex(b.id);
  }
  console.log(
    `seeded: 1 user, ${TAGS.length} tags, ${LISTS.length} lists, ${BOOKMARKS.length} bookmarks ` +
      `(${BOOKMARKS.filter((b) => b.url).length} links, ${BOOKMARKS.filter((b) => !b.url).length} notes)`,
  );
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
