import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { routes } from '../../app.routes';
import { CampaignDetails } from './campaign-api';
import { CampaignDetailsPage } from './campaign-details';

describe('Campaign details', () => {
  let harness: RouterTestingHarness;
  let http: HttpTestingController;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter(routes)],
    });
    http = TestBed.inject(HttpTestingController);
    harness = await RouterTestingHarness.create();
  });

  afterEach(() => http.verify());

  function page(): HTMLElement {
    return harness.routeNativeElement!;
  }

  function campaign(id = 401): CampaignDetails {
    return { id, name: `Campaign ${id}`, alias: null, streams: [] };
  }

  it('shows loading and renders streams and assigned offers in server order', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    expect(page().querySelector('.loading-state')).not.toBeNull();
    const request = http.expectOne('/api/v1/campaigns/401');
    expect(request.request.method).toBe('GET');
    request.flush({
      ...campaign(),
      alias: 'summer',
      streams: [
        {
          id: 9,
          name: 'Offers first',
          type: 'default',
          state: 'active',
          position: 2,
          offers: [
            { offer_id: 902, share: 150, state: 'active' },
            { offer_id: 901, share: 0, state: null },
          ],
        },
        {
          id: 3,
          name: 'Geo second',
          type: 'regular',
          state: 'disabled',
          position: 1,
          offers: [],
        },
      ],
    } satisfies CampaignDetails);
    harness.detectChanges();

    expect(page().querySelector('h1')?.textContent).toBe('Просмотр кампании');
    expect(page().querySelector('.campaign-summary h2')?.textContent).toBe('Campaign 401');
    expect(page().querySelector('.campaign-meta')?.textContent).toContain('summer');
    expect(page().querySelector('.loading-state')).toBeNull();
    const streams = page().querySelectorAll('.stream-card');
    expect(Array.from(streams, (stream) => stream.querySelector('h3')?.textContent)).toEqual([
      'Offers first',
      'Geo second',
    ]);
    const offers = streams[0].querySelectorAll('.assigned-offer');
    expect(Array.from(offers, (offer) => offer.querySelector('h4')?.textContent)).toEqual([
      'Оффер #902',
      'Оффер #901',
    ]);
    expect(Array.from(offers, (offer) => offer.querySelector('strong')?.textContent)).toEqual([
      '150%',
      '0%',
    ]);
    expect(offers[1].textContent).toContain('Не указано');
    expect(streams[1].querySelector('.empty-offers')).not.toBeNull();
    http.expectNone('/api/v1/offers');
  });

  it('renders an empty stream list and an absent alias', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    http.expectOne('/api/v1/campaigns/401').flush(campaign());
    harness.detectChanges();

    expect(page().querySelector('.empty-streams')).not.toBeNull();
    expect(page().querySelector('.stream-card')).toBeNull();
    expect(page().querySelector('.campaign-meta')?.textContent).toContain('Не задан');
    expect(page().querySelector('a.back-link')?.getAttribute('href')).toBe('/campaigns');
  });

  it('handles nullable stream metadata without inventing assigned offers', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    http.expectOne('/api/v1/campaigns/401').flush({
      ...campaign(),
      streams: [
        { id: 7, name: 'Unnamed metadata', type: null, state: null, position: null, offers: [] },
      ],
    } satisfies CampaignDetails);
    harness.detectChanges();

    const stream = page().querySelector('.stream-card')!;
    expect(stream.textContent).toContain('Не указан');
    expect(stream.querySelector('.state-badge')?.textContent).toContain('Не указано');
    expect(stream.querySelector('.stream-meta')?.textContent).toContain('Не указана');
    expect(stream.querySelector('.empty-offers')).not.toBeNull();
    expect(stream.querySelector('.assigned-offer')).toBeNull();
  });

  it('shows a missing campaign without disclosing server details or offering a retry', async () => {
    await harness.navigateByUrl('/campaigns/404', CampaignDetailsPage);
    http
      .expectOne('/api/v1/campaigns/404')
      .flush({ detail: 'private upstream response' }, { status: 404, statusText: 'Not Found' });
    harness.detectChanges();

    expect(page().querySelector('.error-state')?.textContent).toContain('Кампания не найдена');
    expect(page().textContent).not.toContain('private upstream response');
    expect(page().querySelector('[data-testid="retry-campaign"]')).toBeNull();
    http.expectNone('/api/v1/campaigns/404');
  });

  it('keeps gateway errors generic and reloads only after an explicit retry', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    http
      .expectOne('/api/v1/campaigns/401')
      .flush({ detail: 'private upstream response' }, { status: 502, statusText: 'Bad Gateway' });
    harness.detectChanges();

    expect(page().querySelector('.error-state')?.textContent).toContain('Не удалось загрузить');
    expect(page().textContent).not.toContain('private upstream response');
    http.expectNone('/api/v1/campaigns/401');
    page().querySelector<HTMLButtonElement>('[data-testid="retry-campaign"]')!.click();
    harness.detectChanges();
    expect(page().querySelector('.loading-state')).not.toBeNull();
    http.expectOne('/api/v1/campaigns/401').flush(campaign());
    harness.detectChanges();
    expect(page().querySelector('.error-state')).toBeNull();
    expect(page().querySelector('h1')?.textContent).toBe('Просмотр кампании');
    expect(page().querySelector('.campaign-summary h2')?.textContent).toBe('Campaign 401');
  });

  it.each(['0', '-1', '1.5', 'not-a-number', '9007199254740992'])(
    'rejects invalid route identifier %s before requesting campaign data',
    async (id) => {
      await harness.navigateByUrl(`/campaigns/${id}`, CampaignDetailsPage);

      expect(page().querySelector('.error-state')?.textContent).toContain('Некорректный ID');
      expect(page().querySelector('.loading-state')).toBeNull();
      expect(page().querySelector('[data-testid="retry-campaign"]')).toBeNull();
      http.expectNone((request) => request.url.startsWith('/api/'));
    },
  );

  it('cancels the old request when the route changes and renders only the current campaign', async () => {
    const firstPage = await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    const firstRequest = http.expectOne('/api/v1/campaigns/401');

    const secondPage = await harness.navigateByUrl('/campaigns/402', CampaignDetailsPage);

    expect(secondPage).toBe(firstPage);
    expect(firstRequest.cancelled).toBe(true);
    expect(page().querySelector('.loading-state')).not.toBeNull();
    http.expectOne('/api/v1/campaigns/402').flush(campaign(402));
    harness.detectChanges();
    expect(page().querySelector('h1')?.textContent).toBe('Просмотр кампании');
    expect(page().querySelector('.campaign-summary h2')?.textContent).toBe('Campaign 402');
    expect(page().textContent).not.toContain('Campaign 401');
  });

  it('clears loaded details when navigating to another campaign', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    http.expectOne('/api/v1/campaigns/401').flush(campaign());
    harness.detectChanges();

    await harness.navigateByUrl('/campaigns/402', CampaignDetailsPage);

    expect(page().querySelector('.loading-state')).not.toBeNull();
    expect(page().textContent).not.toContain('Campaign 401');
    http.expectOne('/api/v1/campaigns/402').flush(campaign(402));
    harness.detectChanges();
    expect(page().querySelector('h1')?.textContent).toBe('Просмотр кампании');
    expect(page().querySelector('.campaign-summary h2')?.textContent).toBe('Campaign 402');
  });

  it('edits only offer streams and updates confirmed stream details after saving', async () => {
    await harness.navigateByUrl('/campaigns/401', CampaignDetailsPage);
    http.expectOne('/api/v1/campaigns/401').flush({
      ...campaign(),
      streams: [
        {
          id: 7,
          name: 'Offers',
          type: 'default',
          state: 'active',
          position: 2,
          schema: 'landings',
          offers: [{ offer_id: 11, share: 100, state: 'disabled' }],
        },
        {
          id: 8,
          name: 'Geo',
          type: 'regular',
          state: 'active',
          position: 1,
          schema: 'redirect',
          offers: [],
        },
      ],
    } satisfies CampaignDetails);
    harness.detectChanges();
    expect(page().querySelectorAll('[data-testid="edit-offers"]')).toHaveLength(1);
    page().querySelector<HTMLButtonElement>('[data-testid="edit-offers"]')!.click();
    harness.detectChanges();
    http.expectOne('/api/v1/offers').flush([{ id: 12, name: 'New offer' }]);
    harness.detectChanges();
    page().querySelector<HTMLInputElement>('input[type="radio"][value="12"]')!.click();
    harness.detectChanges();
    page().querySelector<HTMLButtonElement>('[data-testid="add-offer"]')!.click();
    harness.detectChanges();
    page().querySelector<HTMLButtonElement>('[data-testid="save-offers"]')!.click();
    http.expectOne('/api/v1/campaigns/401/streams/7/offers').flush({
      id: 7,
      name: 'Confirmed offers',
      type: 'forced',
      state: 'disabled',
      position: 3,
      schema: 'landings',
      offers: [
        { offer_id: 11, share: 50, state: 'disabled' },
        { offer_id: 12, share: 50, state: 'active' },
      ],
    });
    harness.detectChanges();
    const stream = page().querySelector('.stream-card')!;
    expect(stream.querySelector('h3')?.textContent).toBe('Confirmed offers');
    expect(stream.querySelector('.state-badge')?.textContent).toContain('Отключён');
    expect(stream.querySelector('.stream-meta')?.textContent).toContain('Принудительный');
    expect(stream.querySelector('.editor-success')?.textContent).toContain('сохранены');
    http.expectNone('/api/v1/campaigns/401');
  });
});
