import { Component, inject, input } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';

@Component({
  selector: 'app-page-header',
  imports: [RouterLink],
  template: `
    <header class="page-heading">
      <nav class="breadcrumbs" aria-label="Хлебные крошки">
        <a routerLink="/campaigns" [attr.aria-current]="root() ? 'page' : null">Кампании</a>
        @if (!root()) {
          <span aria-hidden="true">/</span>
          @if (breadcrumbLink(); as link) {
            <a [routerLink]="link" aria-current="page">{{ breadcrumbLabel() || title() }}</a>
          } @else {
            <span aria-current="page">{{ breadcrumbLabel() || title() }}</span>
          }
        }
      </nav>
      <h1 id="page-title">{{ title() }}</h1>
      <p>{{ description() }}</p>
    </header>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }
    .page-heading {
      min-height: 160px;
      margin-bottom: 32px;
    }
    .breadcrumbs {
      display: flex;
      align-items: center;
      gap: 8px;
      min-height: 44px;
      margin-bottom: 8px;
      color: var(--muted);
      font-size: 13px;
    }
    .breadcrumbs a {
      display: inline-flex;
      align-items: center;
      min-height: 44px;
      border-radius: 4px;
      color: inherit;
      text-decoration: underline;
      text-decoration-color: transparent;
      text-underline-offset: 4px;
    }
    .breadcrumbs a:hover {
      color: var(--accent);
      text-decoration-color: currentColor;
    }
    .breadcrumbs [aria-current='page'] {
      color: var(--ink);
    }
    h1 {
      min-height: 1.2em;
      margin: 0;
      font-size: 36px;
      font-weight: 500;
      letter-spacing: -1.2px;
      line-height: 1.2;
      overflow-wrap: anywhere;
    }
    p {
      min-height: 3.2em;
      max-width: 640px;
      margin: 16px 0 0;
      color: var(--muted);
      font-size: 15px;
      line-height: 1.6;
    }
    @media (max-width: 479px) {
      .page-heading {
        min-height: 185px;
      }
      h1 {
        font-size: 30px;
      }
      p {
        font-size: 14px;
      }
    }
  `,
})
export class PageHeader {
  readonly description = input.required<string>();
  readonly root = input(false);
  readonly breadcrumbLabel = input<string | null>(null);
  readonly breadcrumbLink = input<string | null>(null);
  protected readonly title = toSignal(inject(ActivatedRoute).title);
}
