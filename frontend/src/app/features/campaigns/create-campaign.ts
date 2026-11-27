import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, DestroyRef, ElementRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, FormGroup, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';
import { ArrowIcon } from '../../shared/arrow-icon';
import { Campaign, CampaignApi, Offer } from './campaign-api';

@Component({
  selector: 'app-create-campaign',
  imports: [ReactiveFormsModule, RouterLink, ArrowIcon],
  templateUrl: './create-campaign.html',
  styleUrl: './create-campaign.scss',
})
export class CreateCampaign {
  private readonly api = inject(CampaignApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly element: ElementRef<HTMLElement> = inject(ElementRef);

  protected readonly form = new FormGroup({
    campaign_name: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.pattern(/\S/)],
    }),
    geo_country: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.pattern(/^\s*[a-zA-Z]{2}\s*$/)],
    }),
    offer_id: new FormControl<number | null>(null, [Validators.required, Validators.min(1)]),
  });
  protected readonly offers = signal<Offer[]>([]);
  protected readonly query = signal('');
  protected readonly loadingOffers = signal(false);
  protected readonly offersError = signal(false);
  protected readonly submitting = signal(false);
  protected readonly error = signal('');
  protected readonly fieldErrors = signal<Record<string, string>>({});
  protected readonly created = signal<Campaign | null>(null);
  protected readonly country = signal('');
  protected readonly selectedOffer = signal<Offer | null>(null);
  protected readonly copied = signal(false);
  protected readonly filteredOffers = computed(() => {
    const query = this.query().trim().toLocaleLowerCase();
    return this.offers().filter((offer) =>
      `${offer.name} ${offer.id}`.toLocaleLowerCase().includes(query),
    );
  });

  constructor() {
    this.loadOffers();
    this.form.controls.geo_country.valueChanges.pipe(takeUntilDestroyed()).subscribe((value) => {
      this.country.set(value.trim().toUpperCase());
    });
    this.form.controls.offer_id.valueChanges.pipe(takeUntilDestroyed()).subscribe((value) => {
      this.selectedOffer.set(this.offers().find((offer) => offer.id === value) ?? null);
      this.fieldErrors.update((errors) => ({ ...errors, offer_id: '' }));
    });
  }

  protected loadOffers(): void {
    this.loadingOffers.set(true);
    this.offersError.set(false);
    this.api
      .getOffers()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loadingOffers.set(false)),
      )
      .subscribe({
        next: (offers) => {
          this.offers.set(offers);
          const id = this.form.controls.offer_id.value;
          if (id !== null && !offers.some((offer) => offer.id === id)) {
            this.form.controls.offer_id.setValue(null);
          } else {
            this.selectedOffer.set(offers.find((offer) => offer.id === id) ?? null);
          }
        },
        error: () => this.offersError.set(true),
      });
  }

  protected updateQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  protected fieldError(field: 'campaign_name' | 'geo_country' | 'offer_id'): string {
    const serverError = this.fieldErrors()[field];
    if (serverError) return serverError;
    const control = this.form.controls[field];
    if (!control.touched || control.valid) return '';
    return {
      campaign_name: 'Введите название кампании.',
      geo_country: 'Введите 2 латинские буквы.',
      offer_id: 'Выберите оффер из списка.',
    }[field];
  }

  protected submit(): void {
    if (this.submitting() || this.created()) return;
    this.form.markAllAsTouched();
    this.fieldErrors.set({});
    this.error.set('');
    if (this.form.invalid) {
      this.focusInvalid();
      return;
    }
    const value = this.form.getRawValue();
    if (value.offer_id === null) return;
    this.submitting.set(true);
    this.api
      .createCampaign({
        campaign_name: value.campaign_name.trim(),
        geo_country: value.geo_country.trim().toUpperCase(),
        offer_id: value.offer_id,
      })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.submitting.set(false)),
      )
      .subscribe({
        next: (campaign) => this.created.set(campaign),
        error: (error: HttpErrorResponse) => this.handleError(error),
      });
  }

  protected reset(): void {
    this.created.set(null);
    this.error.set('');
    this.fieldErrors.set({});
    this.query.set('');
    this.copied.set(false);
    this.form.reset();
    setTimeout(() =>
      this.element.nativeElement.querySelector<HTMLInputElement>('#campaign-name')?.focus(),
    );
  }

  protected async copyName(): Promise<void> {
    const campaign = this.created();
    if (!campaign) return;
    try {
      await navigator.clipboard.writeText(campaign.name);
      this.copied.set(true);
    } catch {
      this.error.set('Не удалось скопировать название. Выделите его вручную.');
    }
  }

  private handleError(error: HttpErrorResponse): void {
    if (error.status === 404) {
      this.fieldErrors.set({
        offer_id: 'Оффер больше недоступен. Обновите список и выберите другой.',
      });
      return;
    }
    if (error.status === 422 && Array.isArray(error.error?.detail)) {
      const errors: Record<string, string> = {};
      for (const issue of error.error.detail) {
        const field = issue.loc?.[1];
        if (typeof field === 'string' && field in this.form.controls) {
          errors[field] = 'Проверьте значение этого поля.';
        }
      }
      this.fieldErrors.set(errors);
      this.error.set('Проверьте данные кампании.');
      return;
    }
    this.error.set(
      error.status === 0
        ? 'Нет связи с сервером. Проверьте подключение перед повторной попыткой.'
        : 'Не удалось подтвердить создание. Проверьте кампании в Keitaro перед повторной попыткой.',
    );
  }

  private focusInvalid(): void {
    setTimeout(() =>
      this.element.nativeElement.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus(),
    );
  }
}
