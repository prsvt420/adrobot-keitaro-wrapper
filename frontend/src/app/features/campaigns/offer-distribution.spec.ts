import { CampaignOffer } from './campaign-api';
import {
  mergeOfferDrafts,
  OfferDraft,
  rebalanceOffers,
  sortOfferDrafts,
} from './offer-distribution';

function row(offerId: number, share: number, flags: Partial<OfferDraft> = {}): OfferDraft {
  return { offer_id: offerId, share, state: 'active', pinned: false, removed: false, ...flags };
}

function shares(rows: readonly OfferDraft[]): Record<number, number> {
  return Object.fromEntries(rows.map((offer) => [offer.offer_id, offer.share]));
}

describe('Offer distribution', () => {
  it('uses persisted flags and discards unconfirmed local state on refresh', () => {
    const drafts = [row(1, 50, { pinned: true }), row(99, 50)];
    const offers = [
      { offer_id: 1, share: 40, state: 'active' },
      { offer_id: 2, share: 60, state: 'active' },
    ];
    const merged = mergeOfferDrafts(drafts, offers, [
      { offer_id: 1, pinned: false, removed: false },
      { offer_id: 2, pinned: true, removed: false },
      { offer_id: 3, pinned: false, removed: true },
    ]);
    expect(merged).toEqual([
      row(2, 60, { pinned: true }),
      row(1, 40),
      { offer_id: 3, share: 0, state: null, pinned: false, removed: true },
    ]);
    expect(drafts[0].pinned).toBe(true);
    expect(drafts[1].offer_id).toBe(99);
  });

  it('takes assignments from Keitaro when an offer is restored externally', () => {
    const merged = mergeOfferDrafts(
      [],
      [{ offer_id: 1, share: 100, state: 'active' }],
      [{ offer_id: 1, pinned: false, removed: true }],
    );
    expect(merged).toEqual([row(1, 100)]);
    expect(mergeOfferDrafts([], [{ offer_id: 1, share: 100, state: 'active' }], [])).toEqual([
      row(1, 100),
    ]);
  });
  it('redistributes a fourth offer to four equal shares without mutating the current draft', () => {
    const rows = Object.freeze([
      Object.freeze(row(1, 34)),
      Object.freeze(row(2, 33)),
      Object.freeze(row(3, 33)),
      Object.freeze(row(4, 0)),
    ]);

    const updated = rebalanceOffers(rows);

    expect(updated.map((offer) => offer.share)).toEqual([25, 25, 25, 25]);
    expect(rows.map((offer) => offer.share)).toEqual([34, 33, 33, 0]);
    expect(updated.every((offer, index) => offer !== rows[index])).toBe(true);
  });

  it('keeps a removed row at zero while dividing its traffic between the remaining offers', () => {
    const updated = rebalanceOffers([
      row(1, 25),
      row(2, 25, { removed: true, pinned: true }),
      row(3, 25),
      row(4, 25),
    ]);

    expect(updated.map((offer) => offer.offer_id)).toEqual([4, 1, 3, 2]);
    expect(shares(updated)).toEqual({ 1: 33, 2: 0, 3: 33, 4: 34 });
    expect(updated[3]).toEqual(row(2, 0, { removed: true }));
  });

  it('restores a removed offer and includes it in the next equal split', () => {
    const removed = rebalanceOffers([
      row(1, 25),
      row(2, 25, { removed: true }),
      row(3, 25),
      row(4, 25),
    ]);

    const restored = rebalanceOffers(
      removed.map((offer) => (offer.offer_id === 2 ? { ...offer, removed: false } : offer)),
    );

    expect(restored).toHaveLength(4);
    expect(restored.every((offer) => !offer.removed && offer.share === 25)).toBe(true);
  });

  it('preserves a pinned 25 percent and divides the remainder into 38 and 37', () => {
    const updated = rebalanceOffers([
      row(1, 25, { pinned: true }),
      row(2, 25),
      row(3, 0),
      row(4, 0, { removed: true }),
    ]);

    expect(updated.map((offer) => offer.offer_id)).toEqual([3, 2, 1, 4]);
    expect(shares(updated)).toEqual({ 1: 25, 2: 37, 3: 38, 4: 0 });
    expect(updated.find((offer) => offer.offer_id === 1)?.pinned).toBe(true);
  });

  it('splits integer rounding fairly across many offers without changing the total', () => {
    const updated = rebalanceOffers(Array.from({ length: 6 }, (_, index) => row(index + 1, 0)));
    const values = updated.map((offer) => offer.share);

    expect(values).toEqual([17, 17, 17, 17, 16, 16]);
    expect(values.reduce((total, share) => total + share, 0)).toBe(100);
  });

  it('does not accumulate rounding drift when rebalancing an unchanged draft', () => {
    const initial = rebalanceOffers([row(1, 0), row(2, 0), row(3, 0)]);
    const updated = rebalanceOffers(initial);

    expect(updated).toEqual(initial);
    expect(updated.map((offer) => offer.share)).toEqual([34, 33, 33]);
    expect(updated.reduce((total, offer) => total + offer.share, 0)).toBe(100);
  });

  it('allows zero traffic for all free offers when a pinned offer holds 100 percent', () => {
    const updated = rebalanceOffers([row(1, 100, { pinned: true }), row(2, 30), row(3, 20)]);

    expect(shares(updated)).toEqual({ 1: 100, 2: 0, 3: 0 });
  });

  it('preserves imported pinned shares when there are no free offers', () => {
    const rows = [row(1, 25, { pinned: true }), row(2, 25, { pinned: true })];

    expect(rebalanceOffers(rows)).toEqual(rows);
    expect(rebalanceOffers([row(1, 150, { pinned: true })])).toEqual([
      row(1, 150, { pinned: true }),
    ]);
  });

  it('rejects negative remaining traffic instead of changing pinned shares', () => {
    const rows = [row(1, 80, { pinned: true }), row(2, 30, { pinned: true }), row(3, 0)];

    expect(() => rebalanceOffers(rows)).toThrow('Закреплённые доли превышают 100%.');
    expect(shares(rows)).toEqual({ 1: 80, 2: 30, 3: 0 });
  });

  it('handles empty and fully removed drafts without creating offers', () => {
    expect(rebalanceOffers([])).toEqual([]);
    expect(rebalanceOffers([row(1, 100, { removed: true, pinned: true })])).toEqual([
      row(1, 0, { removed: true }),
    ]);
  });

  it('sorts active offers by share and keeps tied and removed rows in stable order', () => {
    const rows = [
      row(1, 0, { removed: true }),
      row(2, 33),
      row(3, 34),
      row(4, 0, { removed: true }),
      row(5, 33),
    ];

    expect(sortOfferDrafts(rows).map((offer) => offer.offer_id)).toEqual([3, 2, 5, 1, 4]);
    expect(rows.map((offer) => offer.offer_id)).toEqual([1, 2, 3, 4, 5]);
  });
});

describe('Offer draft refresh', () => {
  it('loads raw server shares without forcing their total to 100', () => {
    const offers: CampaignOffer[] = [
      { offer_id: 1, share: 25, state: 'active' },
      { offer_id: 2, share: 25, state: null },
    ];

    expect(mergeOfferDrafts([], offers)).toEqual([row(1, 25), row(2, 25, { state: null })]);
    expect(offers.map((offer) => offer.share)).toEqual([25, 25]);
  });

  it('keeps removed rows and pin flags after saving while using confirmed server values', () => {
    const rows = [row(1, 25, { pinned: true }), row(2, 75), row(3, 0, { removed: true })];
    const offers: CampaignOffer[] = [
      { offer_id: 1, share: 25, state: 'disabled' },
      { offer_id: 2, share: 75, state: 'active' },
    ];

    expect(mergeOfferDrafts(rows, offers)).toEqual([
      row(2, 75),
      row(1, 25, { state: 'disabled', pinned: true }),
      row(3, 0, { removed: true }),
    ]);
    expect(rows[0].state).toBe('active');
  });

  it('marks offers removed externally and appends new server offers without rebalancing', () => {
    const rows = [row(1, 25), row(2, 25, { pinned: true }), row(3, 50)];

    expect(
      mergeOfferDrafts(rows, [
        { offer_id: 1, share: 25, state: 'active' },
        { offer_id: 4, share: 25, state: 'active' },
      ]),
    ).toEqual([row(1, 25), row(4, 25), row(2, 0, { removed: true }), row(3, 0, { removed: true })]);
  });

  it('restores a previously removed row when it appears on the server again', () => {
    expect(
      mergeOfferDrafts([row(1, 0, { removed: true })], [{ offer_id: 1, share: 150, state: null }]),
    ).toEqual([row(1, 150, { state: null })]);
  });
});
