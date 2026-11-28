import { Component, DestroyRef, ElementRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { PageHeader } from '../../shared/page-header';
import { Campaign, CampaignApi } from './campaign-api';

@Component({
  selector: 'app-campaigns',
  imports: [RouterLink, PageHeader],
  templateUrl: './campaigns.html',
  styleUrl: './campaigns.scss',
})
export class Campaigns {
  private readonly api = inject(CampaignApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly element: ElementRef<HTMLElement> = inject(ElementRef);

  protected readonly pageSize = 20;
  protected readonly campaigns = signal<Campaign[]>([]);
  protected readonly loading = signal(false);
  protected readonly error = signal(false);
  protected readonly offset = signal(0);
  protected readonly hasNext = signal(false);

  constructor() {
    this.loadCampaigns();
  }

  protected loadCampaigns(offset = this.offset()): void {
    if (this.loading()) return;
    const pageChanged = offset !== this.offset();
    this.offset.set(offset);
    this.loading.set(true);
    this.error.set(false);
    this.api
      .getCampaigns(offset, this.pageSize + 1)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (campaigns) => {
          this.hasNext.set(campaigns.length > this.pageSize);
          this.campaigns.set(campaigns.slice(0, this.pageSize));
          if (pageChanged) this.focusList();
        },
        error: () => {
          this.error.set(true);
          if (pageChanged) this.focusList();
        },
      });
  }

  private focusList(): void {
    this.element.nativeElement.querySelector<HTMLElement>('#campaign-list-title')?.focus();
  }
}
