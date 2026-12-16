import { api } from "./api";

// Keep the board in sync with the server.
export function moveCards(cards, column) {
  const moved = [];
  for (const card of cards) {
    if (card.column !== column) {
      card.column = column;
      moved.push(card);
    }
  }
  return api.save(moved);
}

export const isOverdue = (card, now) => card.due < now;
