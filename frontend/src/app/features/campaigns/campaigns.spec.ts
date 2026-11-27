import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Campaign } from './campaign-api';
import { Campaigns } from './campaigns';

describe('Campaign listing', () => {
  let fixture: ComponentFixture<Campaigns>;
  let http: HttpTestingController;
  let page: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [Campaigns],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    fixture = TestBed.createComponent(Campaigns);
    http = TestBed.inject(HttpTestingController);
    page = fixture.nativeElement;
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function campaigns(count: number, firstId = 1): Campaign[] {
    return Array.from({ length: count }, (_, index) => ({
      id: firstId + index,
      name: `Campaign ${firstId + index}`,
      alias: index === 0 ? null : `campaign-${firstId + index}`,
    }));
  }

  function listingRequest(offset: number) {
    const request = http.expectOne((request) => request.url === '/api/v1/campaigns');
    expect(request.request.method).toBe('GET');
    expect(request.request.params.get('offset')).toBe(String(offset));
    expect(request.request.params.get('limit')).toBe('21');
    return request;
  }

  function button(testId: string): HTMLButtonElement {
    return page.querySelector<HTMLButtonElement>(`[data-testid="${testId}"]`)!;
  }

  it('shows loading, links each campaign, and paginates using one lookahead row', () => {
    expect(page.querySelector('.loading-state')).not.toBeNull();
    listingRequest(0).flush(campaigns(21));
    fixture.detectChanges();

    const rows = page.querySelectorAll<HTMLAnchorElement>('a.campaign-row');
    expect(rows).toHaveLength(20);
    expect(rows[0].getAttribute('href')).toBe('/campaigns/1');
    expect(rows[0].textContent).toContain('Campaign 1');
    expect(rows[19].textContent).toContain('Campaign 20');
    expect(page.textContent).not.toContain('Campaign 21');
    expect(page.querySelector('.loading-state')).toBeNull();
    expect(button('previous-page').disabled).toBe(true);
    expect(button('next-page').disabled).toBe(false);

    const nextPage = button('next-page');
    nextPage.focus();
    expect(document.activeElement).toBe(nextPage);
    nextPage.click();
    fixture.detectChanges();
    expect(button('next-page')).toBe(nextPage);
    expect(document.activeElement).toBe(nextPage);
    expect(nextPage.disabled).toBe(true);
    expect(button('previous-page').disabled).toBe(true);
    listingRequest(20).flush(campaigns(1, 21));
    fixture.detectChanges();
    expect(document.activeElement).toBe(page.querySelector('#campaign-list-title'));
    expect(page.querySelectorAll('.campaign-row')).toHaveLength(1);
    expect(page.querySelector('.campaign-row')?.textContent).toContain('Campaign 21');
    expect(button('previous-page').disabled).toBe(false);
    expect(button('next-page').disabled).toBe(true);

    const previousPage = button('previous-page');
    previousPage.focus();
    previousPage.click();
    fixture.detectChanges();
    expect(button('previous-page')).toBe(previousPage);
    listingRequest(0).flush(campaigns(21));
    fixture.detectChanges();
    expect(document.activeElement).toBe(page.querySelector('#campaign-list-title'));
    expect(page.querySelectorAll('.campaign-row')).toHaveLength(20);
    expect(button('previous-page').disabled).toBe(true);
  });

  it('shows an empty catalog without claiming another page exists', () => {
    listingRequest(0).flush([]);
    fixture.detectChanges();

    expect(page.querySelector('.empty-state')).not.toBeNull();
    expect(page.querySelector('.campaign-row')).toBeNull();
    expect(page.querySelector('.error-state')).toBeNull();
    expect(page.querySelector('.pagination')).toBeNull();
  });

  it('allows returning when the next page becomes empty', () => {
    listingRequest(0).flush(campaigns(21));
    fixture.detectChanges();
    button('next-page').click();
    listingRequest(20).flush([]);
    fixture.detectChanges();

    expect(page.querySelector('.empty-state')).not.toBeNull();
    expect(button('previous-page').disabled).toBe(false);
    expect(button('next-page').disabled).toBe(true);
    button('previous-page').click();
    listingRequest(0).flush(campaigns(1));
    fixture.detectChanges();
    expect(page.querySelector('.campaign-row')?.textContent).toContain('Campaign 1');
  });

  it('keeps errors generic and retries the failed page only after an explicit click', () => {
    listingRequest(0).flush(campaigns(21));
    fixture.detectChanges();
    button('next-page').focus();
    button('next-page').click();
    listingRequest(20).flush(
      { detail: 'private upstream response' },
      { status: 502, statusText: 'Bad Gateway' },
    );
    fixture.detectChanges();

    expect(page.querySelector('.error-state')).not.toBeNull();
    expect(document.activeElement).toBe(page.querySelector('#campaign-list-title'));
    expect(button('previous-page').disabled).toBe(false);
    expect(button('next-page').disabled).toBe(true);
    expect(page.textContent).not.toContain('private upstream response');
    http.expectNone((request) => request.url === '/api/v1/campaigns');
    button('retry-campaigns').click();
    fixture.detectChanges();
    expect(page.querySelector('.loading-state')).not.toBeNull();
    listingRequest(20).flush(campaigns(1, 21));
    fixture.detectChanges();
    expect(page.querySelector('.error-state')).toBeNull();
    expect(page.querySelector('.campaign-row')?.textContent).toContain('Campaign 21');
  });

  it('refreshes the current page without resetting its offset', () => {
    listingRequest(0).flush(campaigns(21));
    fixture.detectChanges();
    button('next-page').click();
    listingRequest(20).flush(campaigns(1, 21));
    fixture.detectChanges();

    button('refresh-campaigns').click();
    listingRequest(20).flush([{ id: 21, name: 'Updated campaign', alias: null }]);
    fixture.detectChanges();

    expect(page.querySelector('.campaign-row')?.textContent).toContain('Updated campaign');
    expect(button('previous-page').disabled).toBe(false);
  });
});
