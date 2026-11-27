import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { NavigationEnd, NavigationSkipped, provideRouter, Router } from '@angular/router';
import { filter, firstValueFrom } from 'rxjs';
import { App } from './app';
import { routes } from './app.routes';

describe('Application navigation', () => {
  it('updates the topbar title when navigating between campaigns and creation', async () => {
    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter(routes)],
    });
    const fixture = TestBed.createComponent(App);
    const router = TestBed.inject(Router);
    const http = TestBed.inject(HttpTestingController);
    const page: HTMLElement = fixture.nativeElement;
    fixture.detectChanges();

    await router.navigateByUrl('/campaigns');
    http.expectOne('/api/v1/campaigns?offset=0&limit=21').flush([]);
    fixture.detectChanges();
    expect(page.querySelector('.topbar > span')?.textContent).toBe('Кампании');

    await router.navigateByUrl('/campaigns/new');
    http.expectOne('/api/v1/offers').flush([]);
    fixture.detectChanges();
    expect(page.querySelector('.topbar > span')?.textContent).toBe('Создание кампании');

    await router.navigateByUrl('/campaigns');
    http.expectOne('/api/v1/campaigns?offset=0&limit=21').flush([]);
    fixture.detectChanges();
    expect(page.querySelector('.topbar > span')?.textContent).toBe('Кампании');
    http.verify();
  });
});

describe('Mobile navigation', () => {
  let fixture: ComponentFixture<App>;
  let router: Router;
  let http: HttpTestingController;
  let page: HTMLElement;
  let showModalDescriptor: PropertyDescriptor | undefined;
  let closeDescriptor: PropertyDescriptor | undefined;
  let viewportDescriptor: PropertyDescriptor | undefined;

  beforeEach(async () => {
    showModalDescriptor = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, 'showModal');
    closeDescriptor = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, 'close');
    viewportDescriptor = Object.getOwnPropertyDescriptor(window, 'innerWidth');
    Object.defineProperties(HTMLDialogElement.prototype, {
      showModal: {
        configurable: true,
        value: vi.fn(function (this: HTMLDialogElement) {
          this.setAttribute('open', '');
        }),
      },
      close: {
        configurable: true,
        value: vi.fn(function (this: HTMLDialogElement) {
          if (!this.open) return;
          this.removeAttribute('open');
          this.dispatchEvent(new Event('close'));
        }),
      },
    });
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 600 });

    TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter(routes)],
    });
    fixture = TestBed.createComponent(App);
    router = TestBed.inject(Router);
    http = TestBed.inject(HttpTestingController);
    page = fixture.nativeElement;
    fixture.detectChanges();
    await router.navigateByUrl('/campaigns');
    http.expectOne('/api/v1/campaigns?offset=0&limit=21').flush([]);
    fixture.detectChanges();
  });

  afterEach(() => {
    try {
      fixture.destroy();
      http.verify();
    } finally {
      restoreProperty(HTMLDialogElement.prototype, 'showModal', showModalDescriptor);
      restoreProperty(HTMLDialogElement.prototype, 'close', closeDescriptor);
      restoreProperty(window, 'innerWidth', viewportDescriptor);
    }
  });

  function restoreProperty(
    target: object,
    property: string,
    descriptor: PropertyDescriptor | undefined,
  ): void {
    if (descriptor) {
      Object.defineProperty(target, property, descriptor);
    } else {
      Reflect.deleteProperty(target, property);
    }
  }

  function menuToggle(): HTMLButtonElement {
    return page.querySelector<HTMLButtonElement>('.mobile-header button.menu-toggle')!;
  }

  function openMenu(): HTMLDialogElement {
    menuToggle().click();
    fixture.detectChanges();
    const dialog = page.querySelector<HTMLDialogElement>('#mobile-menu')!;
    expect(dialog.open).toBe(true);
    expect(menuToggle().getAttribute('aria-expanded')).toBe('true');
    return dialog;
  }

  function expectClosed(dialog: HTMLDialogElement): void {
    fixture.detectChanges();
    expect(dialog.open).toBe(false);
    expect(menuToggle().getAttribute('aria-expanded')).toBe('false');
  }

  it('opens its controlled dialog and closes when Escape cancels it', () => {
    expect(menuToggle().getAttribute('aria-controls')).toBe('mobile-menu');
    expect(menuToggle().getAttribute('aria-expanded')).toBe('false');
    const dialog = openMenu();
    expect(dialog.showModal).toHaveBeenCalledOnce();

    const cancellation = new Event('cancel', { cancelable: true });
    dialog.dispatchEvent(cancellation);

    expect(cancellation.defaultPrevented).toBe(true);
    expectClosed(dialog);
  });

  it.each(['.menu-close', '.menu-backdrop'])('closes the menu with %s', (selector) => {
    const dialog = openMenu();

    dialog.querySelector<HTMLElement>(selector)!.click();

    expectClosed(dialog);
  });

  it.each(['/campaigns', '/campaigns/new'])(
    'closes after selecting %s, including the current route',
    async (target) => {
      const dialog = openMenu();
      const navigated = firstValueFrom(
        router.events.pipe(
          filter((event) => event instanceof NavigationEnd || event instanceof NavigationSkipped),
        ),
      );

      dialog.querySelector<HTMLAnchorElement>(`a[href="${target}"]`)!.click();
      await navigated;
      if (target === '/campaigns/new') http.expectOne('/api/v1/offers').flush([]);

      expect(router.url).toBe(target);
      expectClosed(dialog);
    },
  );

  it('closes when navigation completes without clicking a menu link', async () => {
    const dialog = openMenu();

    await router.navigateByUrl('/campaigns/new');
    http.expectOne('/api/v1/offers').flush([]);

    expectClosed(dialog);
  });

  it('keeps the menu at the mobile breakpoint and closes on desktop resize', () => {
    const dialog = openMenu();
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 850 });
    window.dispatchEvent(new Event('resize'));
    fixture.detectChanges();
    expect(dialog.open).toBe(true);

    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 851 });
    window.dispatchEvent(new Event('resize'));

    expectClosed(dialog);
  });
});
