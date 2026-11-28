import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { CampaignStream } from './campaign-api';
import { StreamOfferEditor } from './stream-offer-editor';

describe('Stream offer editor', () => {
  let fixture: ComponentFixture<StreamOfferEditor>;
  let http: HttpTestingController;
  let page: HTMLElement;
  const updateUrl = '/api/v1/campaigns/401/streams/501/offers';

  function stream(): CampaignStream {
    return {
      id: 501,
      name: 'Offers',
      type: 'default',
      state: 'active',
      position: 2,
      schema: 'landings',
      offers: [
        { offer_id: 1, share: 50, state: 'active' },
        { offer_id: 2, share: 50, state: 'disabled' },
      ],
    };
  }

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [StreamOfferEditor],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    fixture = TestBed.createComponent(StreamOfferEditor);
    http = TestBed.inject(HttpTestingController);
    page = fixture.nativeElement;
    fixture.componentRef.setInput('campaignId', 401);
    fixture.componentRef.setInput('stream', stream());
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function button(id: string): HTMLButtonElement {
    return page.querySelector<HTMLButtonElement>(`[data-testid="${id}"]`)!;
  }

  function row(id: number): HTMLElement {
    return page.querySelector<HTMLElement>(`[data-offer-id="${id}"]`)!;
  }

  function click(id: string): void {
    button(id).click();
    fixture.detectChanges();
  }

  function openEditor(): void {
    click('edit-offers');
    http.expectOne('/api/v1/offers').flush([
      { id: 1, name: 'Offer one' },
      { id: 2, name: 'Offer two' },
      { id: 3, name: 'Third offer' },
      { id: 4, name: 'Fourth offer' },
    ]);
    fixture.detectChanges();
  }

  function remove(id: number): void {
    row(id).querySelector<HTMLButtonElement>(`[aria-label="Удалить оффер ${id}"]`)!.click();
    fixture.detectChanges();
  }

  function select(id: number): void {
    const radio = Array.from(page.querySelectorAll<HTMLInputElement>('input[type="radio"]')).find(
      (input) => input.value === String(id),
    )!;
    radio.closest('label')!.click();
    fixture.detectChanges();
  }

  function search(query: string): HTMLInputElement {
    const input = page.querySelector<HTMLInputElement>('input[type="search"]')!;
    input.value = query;
    input.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    return input;
  }

  function add(id: number): void {
    select(id);
    click('add-offer');
  }

  it('restores saved pins and removed history in a newly created editor', () => {
    openEditor();
    row(1).querySelector<HTMLInputElement>('input[type="checkbox"]')!.click();
    fixture.detectChanges();
    remove(2);
    click('save-offers');
    const request = http.expectOne(updateUrl);
    const saved: CampaignStream = {
      ...stream(),
      offers: [{ offer_id: 1, share: 50, state: 'active' }],
      offer_states: [
        { offer_id: 1, pinned: true, removed: false },
        { offer_id: 2, pinned: false, removed: true },
      ],
    };
    expect(request.request.body).toEqual({
      offers: [{ offer_id: 1, share: 50 }],
      offer_states: saved.offer_states,
    });
    request.flush(saved);
    fixture.detectChanges();
    expect(button('save-offers').disabled).toBe(true);

    fixture.destroy();
    fixture = TestBed.createComponent(StreamOfferEditor);
    page = fixture.nativeElement;
    fixture.componentRef.setInput('campaignId', 401);
    fixture.componentRef.setInput('stream', saved);
    fixture.detectChanges();
    expect(row(2).classList.contains('removed')).toBe(true);
    expect(row(2).querySelector('strong')?.textContent).toBe('0%');
    openEditor();
    expect(row(1).querySelector<HTMLInputElement>('input[type="checkbox"]')!.checked).toBe(true);
    add(3);
    expect(row(1).querySelector('strong')?.textContent).toBe('50%');
    expect(row(3).querySelector('strong')?.textContent).toBe('50%');
  });

  it('saves a pin change even when offer assignments do not change', () => {
    openEditor();
    row(1).querySelector<HTMLInputElement>('input[type="checkbox"]')!.click();
    fixture.detectChanges();
    expect(button('save-offers').disabled).toBe(false);
    click('save-offers');
    const request = http.expectOne(updateUrl);
    expect(request.request.body.offers).toEqual([
      { offer_id: 1, share: 50 },
      { offer_id: 2, share: 50 },
    ]);
    expect(request.request.body.offer_states[0]).toEqual({
      offer_id: 1,
      pinned: true,
      removed: false,
    });
    request.flush({ ...stream(), offer_states: request.request.body.offer_states });
    fixture.detectChanges();
    expect(button('save-offers').disabled).toBe(true);
  });

  it('keeps the draft and explains possible upstream changes after a storage failure', () => {
    const changed = vi.fn();
    fixture.componentInstance.changed.subscribe(changed);
    openEditor();
    remove(2);
    click('save-offers');
    http
      .expectOne(updateUrl)
      .flush(
        { detail: 'Campaign state storage is unavailable.' },
        { status: 503, statusText: 'Service Unavailable' },
      );
    fixture.detectChanges();
    expect(row(2).classList.contains('removed')).toBe(true);
    expect(page.querySelector('.editor-error')?.textContent).toContain(
      'Данные Keitaro могли измениться',
    );
    expect(page.querySelector('.editor-success')).toBeNull();
    expect(changed).not.toHaveBeenCalled();
    expect(button('save-offers').disabled).toBe(false);
  });

  it('keeps viewing read-only without catalog requests and excludes redirect streams from editing', () => {
    expect(page.querySelectorAll('.assigned-offer')).toHaveLength(2);
    expect(page.querySelector('.catalog-picker')).toBeNull();
    http.expectNone((request) => request.url.startsWith('/api/'));

    fixture.componentRef.setInput('stream', { ...stream(), schema: 'redirect' });
    fixture.detectChanges();

    expect(page.querySelector('[data-testid="edit-offers"]')).toBeNull();
    expect(page.querySelector('[data-testid="refresh-stream"]')).toBeNull();
    http.expectNone((request) => request.url.startsWith('/api/'));
  });

  it('loads the searchable catalog lazily, rebalances additions, and confirms only successful saves', () => {
    const changed = vi.fn();
    fixture.componentInstance.changed.subscribe(changed);
    openEditor();
    search('THIRD');
    expect(page.querySelectorAll('.offer-row')).toHaveLength(1);
    expect(page.querySelector('.offer-row')?.textContent).toContain('Third offer');
    expect(page.querySelector('.offer-row')?.textContent).toContain('#3');
    expect(page.querySelector('select')).toBeNull();
    add(3);

    expect(row(3).querySelector('strong')?.textContent).toBe('34%');
    expect(row(1).querySelector('strong')?.textContent).toBe('33%');
    expect(row(2).querySelector('strong')?.textContent).toBe('33%');
    http.expectNone(updateUrl);
    click('save-offers');
    const request = http.expectOne(updateUrl);
    expect(request.request.method).toBe('PUT');
    expect(request.request.body).toEqual({
      offers: [
        { offer_id: 3, share: 34 },
        { offer_id: 1, share: 33 },
        { offer_id: 2, share: 33 },
      ],
      offer_states: [3, 1, 2].map((offer_id) => ({ offer_id, pinned: false, removed: false })),
    });
    expect(changed).not.toHaveBeenCalled();
    expect(page.querySelector('.editor-success')).toBeNull();
    request.flush({
      ...stream(),
      offers: [
        { offer_id: 3, share: 34, state: 'active' },
        { offer_id: 1, share: 33, state: 'active' },
        { offer_id: 2, share: 33, state: 'disabled' },
      ],
    } satisfies CampaignStream);
    fixture.detectChanges();
    expect(changed).toHaveBeenCalledOnce();
    expect(page.querySelector('.editor-success')?.textContent).toContain('сохранены');
    expect(button('save-offers').disabled).toBe(true);
    click('cancel-offers');
    click('edit-offers');
    http.expectNone('/api/v1/offers');
  });

  it('keeps a selected offer while filtering and adds it even when its row is hidden', () => {
    openEditor();
    select(3);
    const input = page.querySelector<HTMLInputElement>('input[type="search"]')!;
    input.focus();
    search('no matching offer');

    expect(document.activeElement).toBe(input);
    expect(page.querySelector('.no-results')?.textContent).toContain('Измените запрос');
    expect(page.querySelector('.picker-footer')?.textContent).toContain('Выбран #3');
    expect(page.querySelector('input[type="radio"]')).toBeNull();
    expect(button('add-offer').disabled).toBe(false);

    click('add-offer');

    expect(row(3).querySelector('h4')?.textContent).toBe('Third offer');
    expect(page.querySelector('.picker-footer')?.textContent).toContain('Выберите один оффер');
    expect(button('add-offer').disabled).toBe(true);
    search('');
    expect(page.querySelectorAll('.offer-row')).toHaveLength(1);
    expect(page.querySelector('.offer-row')?.textContent).toContain('Fourth offer');
    expect(page.querySelectorAll('[data-offer-id="3"]')).toHaveLength(1);
    http.expectNone((request) => request.url.startsWith('/api/'));
  });

  it('distinguishes an empty catalog from offers already listed and preserves restoration', () => {
    click('edit-offers');
    http.expectOne('/api/v1/offers').flush([]);
    fixture.detectChanges();
    expect(page.querySelector('.no-results')?.textContent).toContain('В Keitaro пока нет');
    expect(button('add-offer').disabled).toBe(true);

    const secondFixture = TestBed.createComponent(StreamOfferEditor);
    secondFixture.componentRef.setInput('campaignId', 401);
    secondFixture.componentRef.setInput('stream', { ...stream(), id: 502 });
    secondFixture.detectChanges();
    const secondPage: HTMLElement = secondFixture.nativeElement;
    secondPage.querySelector<HTMLButtonElement>('[data-testid="edit-offers"]')!.click();
    http.expectOne('/api/v1/offers').flush([
      { id: 1, name: 'Offer one' },
      { id: 2, name: 'Offer two' },
    ]);
    secondFixture.detectChanges();
    expect(secondPage.querySelector('.no-results')?.textContent).toContain(
      'Все офферы уже в списке',
    );
    secondPage.querySelector<HTMLButtonElement>('[aria-label="Удалить оффер 1"]')!.click();
    secondFixture.detectChanges();
    expect(secondPage.querySelector('input[type="radio"]')).toBeNull();
    expect(secondPage.querySelector('.no-results')?.textContent).toContain('Вернуть');
    const restore = secondPage.querySelector<HTMLButtonElement>('[aria-label="Вернуть оффер 1"]')!;
    expect(restore.querySelector('svg')).toBeNull();
    restore.click();
    secondFixture.detectChanges();
    expect(secondPage.querySelector('[data-offer-id="1"]')?.classList.contains('removed')).toBe(
      false,
    );
    expect(secondPage.querySelectorAll('[data-offer-id="1"]')).toHaveLength(1);
  });

  it('uses independent native radio groups for separate streams', () => {
    openEditor();
    select(3);
    const firstRadio = page.querySelector<HTMLInputElement>('input[type="radio"]')!;
    const secondFixture = TestBed.createComponent(StreamOfferEditor);
    secondFixture.componentRef.setInput('campaignId', 401);
    secondFixture.componentRef.setInput('stream', { ...stream(), id: 502 });
    secondFixture.detectChanges();
    const secondPage: HTMLElement = secondFixture.nativeElement;
    secondPage.querySelector<HTMLButtonElement>('[data-testid="edit-offers"]')!.click();
    http.expectOne('/api/v1/offers').flush([{ id: 3, name: 'Third offer' }]);
    secondFixture.detectChanges();
    const secondRadio = secondPage.querySelector<HTMLInputElement>('input[type="radio"]')!;

    secondRadio.closest('label')!.click();
    secondFixture.detectChanges();

    expect(firstRadio.name).toBe('stream-offer-501');
    expect(secondRadio.name).toBe('stream-offer-502');
    expect(firstRadio.checked).toBe(true);
    expect(secondRadio.checked).toBe(true);
    expect(page.querySelector('.picker-footer')?.textContent).toContain('Выбран #3');
    expect(secondPage.querySelector('.picker-footer')?.textContent).toContain('Выбран #3');
  });

  it('marks pins as unsaved and restores confirmed shares and flags on cancel', () => {
    fixture.componentRef.setInput('stream', {
      ...stream(),
      offers: stream().offers.map((offer) => ({ ...offer, share: 25 })),
    });
    fixture.detectChanges();
    openEditor();
    row(1).querySelector<HTMLInputElement>('input[type="checkbox"]')!.click();
    fixture.detectChanges();
    expect(button('save-offers').disabled).toBe(false);
    remove(2);
    expect(row(1).querySelector('strong')?.textContent).toBe('25%');
    add(3);
    expect(row(3).querySelector('strong')?.textContent).toBe('75%');
    expect(row(1).querySelector('strong')?.textContent).toBe('25%');
    click('cancel-offers');
    expect(page.querySelector('[data-offer-id="3"]')).toBeNull();
    expect(row(1).querySelector('strong')?.textContent).toBe('25%');
    expect(row(2).querySelector('strong')?.textContent).toBe('25%');
    click('edit-offers');
    expect(row(1).querySelector<HTMLInputElement>('input[type="checkbox"]')!.checked).toBe(false);
    http.expectNone((request) => request.method === 'PUT');
  });

  it('retains removed zero-share rows after saving and can restore them later', () => {
    openEditor();
    remove(1);
    expect(row(1).classList.contains('removed')).toBe(true);
    expect(row(1).querySelector('strong')?.textContent).toBe('0%');
    click('save-offers');
    const request = http.expectOne(updateUrl);
    expect(request.request.body).toEqual({
      offers: [{ offer_id: 2, share: 100 }],
      offer_states: [
        { offer_id: 2, pinned: false, removed: false },
        { offer_id: 1, pinned: false, removed: true },
      ],
    });
    request.flush({ ...stream(), offers: [{ offer_id: 2, share: 100, state: 'disabled' }] });
    fixture.detectChanges();
    expect(row(1).classList.contains('removed')).toBe(true);
    row(1).querySelector<HTMLButtonElement>('[aria-label="Вернуть оффер 1"]')!.click();
    fixture.detectChanges();
    expect(row(1).querySelector('strong')?.textContent).toBe('50%');
    expect(row(2).querySelector('strong')?.textContent).toBe('50%');
    expect(button('save-offers').disabled).toBe(false);
    click('cancel-offers');
    expect(row(1).classList.contains('removed')).toBe(true);
    expect(row(2).querySelector('strong')?.textContent).toBe('100%');
  });

  it('keeps failed saves as drafts and retries the same replacement only after an explicit click', () => {
    const changed = vi.fn();
    fixture.componentInstance.changed.subscribe(changed);
    openEditor();
    remove(1);
    click('refresh-stream');
    expect(page.querySelector('.refresh-confirmation')).not.toBeNull();
    click('save-offers');
    expect(page.querySelector('.refresh-confirmation')).toBeNull();
    const firstRequest = http.expectOne(updateUrl);
    const body = firstRequest.request.body;
    firstRequest.flush(
      { detail: 'private upstream response' },
      { status: 502, statusText: 'Bad Gateway' },
    );
    fixture.detectChanges();
    expect(page.querySelector('.editor-error')?.textContent).toContain('остались в черновике');
    expect(page.textContent).not.toContain('private upstream response');
    expect(row(2).querySelector('strong')?.textContent).toBe('100%');
    expect(button('save-offers').disabled).toBe(false);
    expect(changed).not.toHaveBeenCalled();
    expect(page.querySelector('.editor-success')).toBeNull();
    http.expectNone(updateUrl);
    click('save-offers');
    const retryRequest = http.expectOne(updateUrl);
    expect(retryRequest.request.method).toBe('PUT');
    expect(retryRequest.request.body).toEqual(body);
    expect(changed).not.toHaveBeenCalled();
    expect(page.querySelector('.editor-success')).toBeNull();
    retryRequest.flush({ ...stream(), offers: [{ offer_id: 2, share: 100, state: 'disabled' }] });
    fixture.detectChanges();
    expect(changed).toHaveBeenCalledOnce();
    expect(page.querySelector('.editor-success')?.textContent).toContain('сохранены');
    expect(button('save-offers').disabled).toBe(true);
    http.expectNone('/api/v1/campaigns/401');
  });

  it('replaces dirty edits only after confirmation and preserves partial shares received on refresh', () => {
    openEditor();
    select(3);
    remove(1);
    click('refresh-stream');
    expect(page.querySelector('.refresh-confirmation')).not.toBeNull();
    http.expectNone('/api/v1/campaigns/401');
    click('confirm-refresh');
    http.expectOne('/api/v1/campaigns/401').flush({
      id: 401,
      name: 'Campaign',
      alias: null,
      streams: [
        {
          ...stream(),
          offers: [
            ...stream().offers.map((offer) => ({ ...offer, share: 25 })),
            { offer_id: 3, share: 0, state: 'active' },
          ],
        },
      ],
    });
    fixture.detectChanges();
    expect(row(1).classList.contains('removed')).toBe(false);
    expect(row(1).querySelector('strong')?.textContent).toBe('25%');
    expect(row(2).querySelector('strong')?.textContent).toBe('25%');
    expect(page.querySelector('.editor-summary')?.textContent).toContain('50%');
    expect(page.querySelector('.editor-error')).toBeNull();
    expect(button('save-offers').disabled).toBe(true);
    expect(button('add-offer').disabled).toBe(true);
    expect(page.querySelector('.picker-footer')?.textContent).toContain('Выберите один оффер');
  });

  it.each([404, 422])(
    'preserves edits when saving returns %s without exposing the server response',
    (status) => {
      openEditor();
      remove(1);
      click('save-offers');
      http
        .expectOne(updateUrl)
        .flush({ detail: 'private details' }, { status, statusText: 'Rejected' });
      fixture.detectChanges();
      expect(page.querySelector('.editor-error')).not.toBeNull();
      expect(page.textContent).not.toContain('private details');
      expect(row(1).classList.contains('removed')).toBe(true);
      expect(button('save-offers').disabled).toBe(false);
      http.expectNone(updateUrl);
    },
  );

  it('allows removing the last offer and saves an empty replacement list', () => {
    openEditor();
    remove(1);
    remove(2);
    click('save-offers');
    const request = http.expectOne(updateUrl);
    expect(request.request.body).toEqual({
      offers: [],
      offer_states: [2, 1].map((offer_id) => ({ offer_id, pinned: false, removed: true })),
    });
    request.flush({ ...stream(), offers: [] });
    fixture.detectChanges();
    expect(page.querySelectorAll('.assigned-offer.removed')).toHaveLength(2);
    expect(page.querySelector('.editor-success')).not.toBeNull();
  });

  it('reports a failed catalog load without automatically retrying or disabling existing offers', () => {
    click('edit-offers');
    http.expectOne('/api/v1/offers').flush({}, { status: 502, statusText: 'Bad Gateway' });
    fixture.detectChanges();
    expect(page.querySelector('.catalog-error')).not.toBeNull();
    http.expectNone('/api/v1/offers');
    remove(1);
    expect(row(2).querySelector('strong')?.textContent).toBe('100%');
    expect(button('save-offers').disabled).toBe(false);
  });
});
