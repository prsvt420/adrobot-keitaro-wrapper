import { NgTemplateOutlet } from '@angular/common';
import { Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter, map, tap } from 'rxjs';
import { ArrowIcon } from './shared/arrow-icon';

@Component({
  selector: 'app-root',
  imports: [NgTemplateOutlet, RouterLink, RouterLinkActive, RouterOutlet, ArrowIcon],
  host: { '(window:resize)': 'onViewportResize()' },
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly router = inject(Router);
  private readonly mobileMenu = viewChild<ElementRef<HTMLDialogElement>>('mobileMenu');
  private readonly menuToggle = viewChild<ElementRef<HTMLButtonElement>>('menuToggle');

  protected readonly menuOpen = signal(false);

  protected readonly pageTitle = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd => event instanceof NavigationEnd),
      tap(() => this.closeMenu()),
      map(() => this.activePageTitle()),
    ),
    { initialValue: this.activePageTitle() },
  );

  protected openMenu(): void {
    const dialog = this.mobileMenu()?.nativeElement;
    if (!dialog || dialog.open) return;
    dialog.showModal();
    this.menuOpen.set(true);
  }

  protected closeMenu(event?: Event): void {
    event?.preventDefault();
    const dialog = this.mobileMenu()?.nativeElement;
    this.menuOpen.set(false);
    if (!dialog?.open) return;
    dialog.close();
    this.menuToggle()?.nativeElement.focus({ preventScroll: true });
  }

  protected onMenuClosed(): void {
    this.menuOpen.set(false);
  }

  protected onViewportResize(): void {
    if (window.innerWidth > 850) this.closeMenu();
  }

  private activePageTitle(): string {
    let route = this.router.routerState.snapshot.root;
    let title = route.title ?? 'Создание кампании';
    while (route.firstChild) {
      route = route.firstChild;
      title = route.title ?? title;
    }
    return title;
  }
}
