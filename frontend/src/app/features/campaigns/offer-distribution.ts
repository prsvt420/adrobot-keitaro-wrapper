import { CampaignOffer, StreamOfferState } from './campaign-api';

export interface OfferDraft extends CampaignOffer {
  pinned: boolean;
  removed: boolean;
}

export function sortOfferDrafts(rows: readonly OfferDraft[]): OfferDraft[] {
  return rows
    .map((row) => ({ ...row }))
    .sort((first, second) => {
      if (first.removed !== second.removed) return Number(first.removed) - Number(second.removed);
      return first.removed ? 0 : second.share - first.share;
    });
}

export function rebalanceOffers(rows: readonly OfferDraft[]): OfferDraft[] {
  const normalized = rows.map((row) =>
    row.removed ? { ...row, share: 0, pinned: false } : { ...row },
  );
  const freeCount = normalized.filter((row) => !row.removed && !row.pinned).length;
  if (freeCount === 0) return sortOfferDrafts(normalized);

  const pinnedShare = normalized.reduce(
    (total, row) => total + (!row.removed && row.pinned ? row.share : 0),
    0,
  );
  if (pinnedShare > 100) throw new Error('Закреплённые доли превышают 100%.');

  const remainingShare = 100 - pinnedShare;
  const baseShare = Math.floor(remainingShare / freeCount);
  const remainder = remainingShare % freeCount;
  const freeOffers = normalized.filter((row) => !row.removed && !row.pinned);
  const alreadyBalanced =
    freeOffers.reduce((total, row) => total + row.share, 0) === remainingShare &&
    freeOffers.every((row) => row.share === baseShare || row.share === baseShare + 1);
  if (alreadyBalanced) return sortOfferDrafts(normalized);

  let freeIndex = 0;

  return sortOfferDrafts(
    normalized.map((row) => {
      if (row.removed || row.pinned) return row;
      const share = baseShare + (freeIndex >= freeCount - remainder ? 1 : 0);
      freeIndex += 1;
      return { ...row, share };
    }),
  );
}

export function mergeOfferDrafts(
  rows: readonly OfferDraft[],
  offers: readonly CampaignOffer[],
  offerStates?: readonly StreamOfferState[],
): OfferDraft[] {
  if (offerStates !== undefined) {
    const states = new Map(offerStates.map((state) => [state.offer_id, state]));
    const assignedIds = new Set(offers.map((offer) => offer.offer_id));
    const merged: OfferDraft[] = offers.map((offer) => ({
      ...offer,
      pinned: states.get(offer.offer_id)?.pinned ?? false,
      removed: false,
    }));
    for (const state of offerStates) {
      if (!assignedIds.has(state.offer_id)) {
        merged.push({
          offer_id: state.offer_id,
          share: 0,
          state: null,
          pinned: false,
          removed: true,
        });
      }
    }
    return sortOfferDrafts(merged);
  }
  const serverOffers = new Map(offers.map((offer) => [offer.offer_id, offer]));
  const knownIds = new Set(rows.map((row) => row.offer_id));
  const merged = rows.map((row): OfferDraft => {
    const offer = serverOffers.get(row.offer_id);
    return offer
      ? { ...offer, pinned: row.pinned, removed: false }
      : { ...row, share: 0, pinned: false, removed: true };
  });

  for (const offer of offers) {
    if (!knownIds.has(offer.offer_id)) {
      merged.push({ ...offer, pinned: false, removed: false });
      knownIds.add(offer.offer_id);
    }
  }

  return sortOfferDrafts(merged);
}
