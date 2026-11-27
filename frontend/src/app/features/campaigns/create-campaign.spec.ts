import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { CreateCampaign } from './create-campaign';

describe('Campaign creation', () => {
  let fixture: ComponentFixture<CreateCampaign>;
  let http: HttpTestingController;
  let page: HTMLElement;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CreateCampaign],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    fixture = TestBed.createComponent(CreateCampaign);
    http = TestBed.inject(HttpTestingController);
    page = fixture.nativeElement;
    http.expectOne('/api/v1/offers').flush([
      { id: 902, name: 'Summer offer' },
      { id: 903, name: 'Travel offer' },
    ]);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  function input(selector: string, value: string) {
    const element = page.querySelector<HTMLInputElement>(selector)!;
    element.value = value;
    element.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
  }

  function fillForm() {
    input('#campaign-name', '  Summer  ');
    input('#geo-country', ' ru ');
    page.querySelector<HTMLInputElement>('input[type=radio]')!.click();
    fixture.detectChanges();
  }

  function submit() {
    page
      .querySelector('form')!
      .dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
  }

  it('rejects invalid input before sending a creation request', () => {
    submit();
    http.expectNone('/api/v1/campaigns');
    expect(page.querySelector('#name-error')?.textContent).toContain('Введите название');
    expect(page.querySelector('#country-error')?.textContent).toContain('2 латинские буквы');
    expect(page.querySelector('#name-help')).toBeNull();
    expect(page.querySelector('#country-help')).toBeNull();
    expect(page.querySelector('#campaign-name')?.getAttribute('aria-describedby')).toBe(
      'name-error',
    );
    expect(page.querySelector('#offer-error')?.textContent).toContain('Выберите оффер');
  });

  it('searches offers by name and identifier without clearing selection', () => {
    for (const radio of page.querySelectorAll<HTMLInputElement>('input[type=radio]')) {
      expect(radio.name).toBe('offer_id');
    }
    fillForm();
    input('#offer-search', '903');
    expect(page.querySelectorAll('.offer-row')).toHaveLength(1);
    expect(page.querySelector('.offer-row')?.textContent).toContain('Travel offer');
    expect(page.querySelector('.picker-footer')?.textContent).toContain('Выбран #902');
    input('#offer-search', 'missing');
    expect(page.querySelector('.no-results')?.textContent).toContain('не найдены');
  });

  it('sends normalized input once and shows success only after the response', () => {
    fillForm();
    submit();
    const request = http.expectOne('/api/v1/campaigns');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      campaign_name: 'Summer',
      geo_country: 'RU',
      offer_id: 902,
    });
    expect(page.querySelector('.success-panel')).toBeNull();
    expect(page.querySelector<HTMLButtonElement>('button[type=submit]')!.disabled).toBe(true);
    submit();
    http.expectNone('/api/v1/campaigns');
    request.flush({ id: 401, name: 'test_tokarev_campaign_Summer', alias: null });
    fixture.detectChanges();
    expect(page.querySelector('.success-panel')?.textContent).toContain(
      'test_tokarev_campaign_Summer',
    );
    page.querySelector<HTMLButtonElement>('.success-panel .primary')!.click();
    fixture.detectChanges();
    expect(page.querySelector<HTMLInputElement>('#campaign-name')!.value).toBe('');
  });

  it('retains entered data when creation fails and does not retry automatically', () => {
    fillForm();
    submit();
    http
      .expectOne('/api/v1/campaigns')
      .flush({ detail: 'internal data' }, { status: 502, statusText: 'Bad Gateway' });
    fixture.detectChanges();
    expect(page.querySelector<HTMLInputElement>('#campaign-name')!.value).toBe('  Summer  ');
    expect(page.querySelector('[role=alert]')?.textContent).toContain('Проверьте кампании');
    expect(page.textContent).not.toContain('internal data');
    expect(page.querySelector('.success-panel')).toBeNull();
    http.expectNone('/api/v1/campaigns');
  });

  it('shows missing-offer and validation errors beside the affected field', () => {
    fillForm();
    submit();
    http.expectOne('/api/v1/campaigns').flush({}, { status: 404, statusText: 'Not Found' });
    fixture.detectChanges();
    expect(page.querySelector('#offer-error')?.textContent).toContain('больше недоступен');
    submit();
    http
      .expectOne('/api/v1/campaigns')
      .flush(
        { detail: [{ loc: ['body', 'campaign_name'] }] },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
    fixture.detectChanges();
    expect(page.querySelector('#name-error')?.textContent).toContain('Проверьте значение');
  });

  it('allows retrying a failed offer load and handles an empty catalog', () => {
    page.querySelector<HTMLButtonElement>('.text-button')!.click();
    http.expectOne('/api/v1/offers').flush({}, { status: 502, statusText: 'Bad Gateway' });
    fixture.detectChanges();
    expect(page.querySelector('.error-state')?.textContent).toContain('Не удалось загрузить');
    expect(page.querySelector<HTMLButtonElement>('button[type=submit]')!.disabled).toBe(true);
    page.querySelector<HTMLButtonElement>('.text-button')!.click();
    http.expectOne('/api/v1/offers').flush([]);
    fixture.detectChanges();
    expect(page.querySelector('.list-state')?.textContent).toContain('нет доступных офферов');
  });
});
