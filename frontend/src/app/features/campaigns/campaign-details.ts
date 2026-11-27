import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, distinctUntilChanged, map, of, startWith, Subject, switchMap } from 'rxjs';
import { ArrowIcon } from '../../shared/arrow-icon';
import { CampaignApi, CampaignDetails } from './campaign-api';

type DetailsState =
  | { status: 'loading' }
  | { status: 'ready'; campaign: CampaignDetails }
  | { status: 'missing' | 'invalid' | 'error' };

@Component({
  selector: 'app-campaign-details',
  imports: [RouterLink, ArrowIcon],
  templateUrl: './campaign-details.html',
  styleUrl: './campaign-details.scss',
})
export class CampaignDetailsPage {
  private readonly api = inject(CampaignApi);
  private readonly route = inject(ActivatedRoute);
  private readonly reloadRequests = new Subject<void>();

  protected readonly campaignId = signal<number | null>(null);
  protected readonly state = signal<DetailsState>({ status: 'loading' });

  constructor() {
    this.route.paramMap
      .pipe(
        map((params) => params.get('id')),
        distinctUntilChanged(),
        switchMap((rawId) => {
          const id = rawId && /^\d+$/.test(rawId) ? Number(rawId) : NaN;
          if (!Number.isSafeInteger(id) || id <= 0) {
            this.campaignId.set(null);
            return of<DetailsState>({ status: 'invalid' });
          }

          this.campaignId.set(id);
          return this.reloadRequests.pipe(
            startWith(undefined),
            switchMap(() =>
              this.api.getCampaign(id).pipe(
                map((campaign): DetailsState => ({ status: 'ready', campaign })),
                catchError((error: unknown) =>
                  of<DetailsState>({
                    status:
                      error instanceof HttpErrorResponse && error.status === 404
                        ? 'missing'
                        : 'error',
                  }),
                ),
                startWith<DetailsState>({ status: 'loading' }),
              ),
            ),
          );
        }),
        takeUntilDestroyed(),
      )
      .subscribe((state) => this.state.set(state));
  }

  protected retry(): void {
    this.reloadRequests.next();
  }

  protected streamType(type: string | null): string {
    switch (type) {
      case 'regular':
        return 'Обычный';
      case 'default':
        return 'По умолчанию';
      case 'forced':
        return 'Принудительный';
      default:
        return type ?? 'Не указан';
    }
  }

  protected stateLabel(state: string | null): string {
    switch (state) {
      case 'active':
        return 'Активен';
      case 'disabled':
        return 'Отключён';
      default:
        return state ?? 'Не указано';
    }
  }
}
