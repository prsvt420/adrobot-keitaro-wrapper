import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ArrowIcon } from '../../shared/arrow-icon';

@Component({
  selector: 'app-campaigns',
  imports: [RouterLink, ArrowIcon],
  template: `
    <h1>Кампании</h1>
    <p class="intro">Создавайте кампании и настраивайте распределение трафика.</p>
    <section aria-labelledby="create-title">
      <h2 id="create-title">Создание кампании</h2>
      <p>Название, страна и оффер — два потока настроятся автоматически.</p>
      <a class="button primary" routerLink="/campaigns/new">
        Создать кампанию <app-arrow-icon />
      </a>
    </section>
  `,
  styles: `
    h1 {
      margin: 0;
      font-size: 36px;
      font-weight: 500;
      letter-spacing: -1.2px;
    }
    .intro {
      margin: 16px 0 32px;
      color: var(--muted);
      line-height: 1.7;
    }
    section {
      padding: 32px;
      max-width: 720px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 12px;
    }
    h2 {
      margin: 0;
      font-size: 20px;
      font-weight: 500;
    }
    section p {
      margin: 16px 0 24px;
      color: var(--muted);
      line-height: 1.7;
    }
    a {
      text-decoration: none;
    }
    @media (max-width: 479px) {
      h1 {
        font-size: 30px;
      }
      section {
        padding: 24px;
      }
      a {
        width: 100%;
      }
    }
  `,
})
export class Campaigns {}
