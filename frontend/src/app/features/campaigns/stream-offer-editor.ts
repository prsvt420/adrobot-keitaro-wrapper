import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  DestroyRef,
  inject,
  input,
  OnChanges,
  output,
  signal,
  SimpleChanges,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import { CampaignApi, CampaignStream, Offer } from './campaign-api';
import { mergeOfferDrafts, OfferDraft, rebalanceOffers } from './offer-distribution';

@Component({
  selector: 'app-stream-offer-editor',
  templateUrl: './stream-offer-editor.html',
  styleUrl: './stream-offer-editor.scss',
})
export class StreamOfferEditor implements OnChanges {
  readonly campaignId = input.required<number>();
  readonly stream = input.required<CampaignStream>();
  readonly changed = output<CampaignStream>();

  private readonly api = inject(CampaignApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly confirmedRows = signal<OfferDraft[]>([]);
  private catalogLoaded = false;

  protected readonly rows = signal<OfferDraft[]>([]);
  protected readonly editing = signal(false);
  protected readonly busy = signal<'save' | 'refresh' | null>(null);
  protected readonly catalog = signal<Offer[]>([]);
  protected readonly catalogLoading = signal(false);
  protected readonly catalogError = signal(false);
  protected readonly query = signal('');
  protected readonly selectedOffer = signal<number | null>(null);
  protected readonly error = signal('');
  protected readonly success = signal('');
  protected readonly confirmRefresh = signal(false);
  protected readonly editable = computed(
    () =>
      this.stream().schema === 'landings' ||
      (this.stream().schema === undefined && this.stream().offers.length > 0),
  );
  protected readonly totalShare = computed(() =>
    this.rows().reduce((total, row) => total + (row.removed ? 0 : row.share), 0),
  );
  protected readonly dirty = computed(() => {
    const current = this.rows()
      .map((row) => `${row.offer_id}:${row.share}:${row.pinned}:${row.removed}`)
      .sort();
    const confirmed = this.confirmedRows()
      .map((row) => `${row.offer_id}:${row.share}:${row.pinned}:${row.removed}`)
      .sort();
    return current.join('|') !== confirmed.join('|');
  });
  protected readonly addableOffers = computed(() => {
    const knownIds = new Set(this.rows().map((row) => row.offer_id));
    return this.catalog().filter((offer) => !knownIds.has(offer.id));
  });
  protected readonly availableOffers = computed(() => {
    const query = this.query().trim().toLocaleLowerCase();
    return this.addableOffers().filter((offer) =>
      `${offer.name} ${offer.id}`.toLocaleLowerCase().includes(query),
    );
  });
  protected readonly selectedCatalogOffer = computed(() =>
    this.addableOffers().find((offer) => offer.id === this.selectedOffer()),
  );

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['stream']) {
      const rows = mergeOfferDrafts(this.rows(), this.stream().offers, this.stream().offer_states);
      this.rows.set(rows);
      this.confirmedRows.set(rows.map((row) => ({ ...row })));
      if (!this.editable()) this.editing.set(false);
    }
  }

  protected startEditing(): void {
    this.editing.set(true);
    this.success.set('');
    this.loadCatalog();
  }

  protected loadCatalog(): void {
    if (this.catalogLoaded || this.catalogLoading()) return;
    this.catalogLoading.set(true);
    this.catalogError.set(false);
    this.api
      .getOffers()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.catalogLoading.set(false)),
      )
      .subscribe({
        next: (offers) => {
          this.catalog.set(offers);
          this.catalogLoaded = true;
        },
        error: () => this.catalogError.set(true),
      });
  }

  protected updateQuery(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  protected selectOffer(id: number): void {
    this.selectedOffer.set(id);
  }

  protected addOffer(): void {
    const id = this.selectedOffer();
    if (!id || !this.selectedCatalogOffer()) return;
    this.applyChange([
      ...this.rows(),
      { offer_id: id, share: 0, state: 'active', pinned: false, removed: false },
    ]);
    this.selectedOffer.set(null);
  }

  protected removeOffer(id: number): void {
    this.applyChange(
      this.rows().map((row) =>
        row.offer_id === id ? { ...row, share: 0, removed: true, pinned: false } : row,
      ),
    );
  }

  protected restoreOffer(id: number): void {
    this.applyChange(
      this.rows().map((row) => (row.offer_id === id ? { ...row, removed: false } : row)),
    );
  }

  protected togglePin(id: number, event: Event): void {
    const pinned = (event.target as HTMLInputElement).checked;
    this.rows.update((rows) => rows.map((row) => (row.offer_id === id ? { ...row, pinned } : row)));
    this.error.set('');
  }

  protected cancel(): void {
    this.rows.set(this.confirmedRows().map((row) => ({ ...row })));
    this.editing.set(false);
    this.error.set('');
    this.success.set('');
    this.confirmRefresh.set(false);
    this.selectedOffer.set(null);
  }

  protected save(): void {
    if (this.busy() || !this.dirty()) return;
    this.confirmRefresh.set(false);
    this.busy.set('save');
    this.error.set('');
    this.success.set('');
    const offers = this.rows()
      .filter((row) => !row.removed)
      .map((row) => ({ offer_id: row.offer_id, share: row.share }));
    const offerStates = this.rows().map((row) => ({
      offer_id: row.offer_id,
      pinned: row.pinned,
      removed: row.removed,
    }));
    this.api
      .updateStreamOffers(this.campaignId(), this.stream().id, offers, offerStates)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(null)),
      )
      .subscribe({
        next: (stream) => {
          this.acceptStream(stream);
          this.success.set('Офферы и настройки редактора сохранены.');
        },
        error: (error: unknown) => {
          if (error instanceof HttpErrorResponse && error.status === 404) {
            this.error.set(
              'Кампания, поток или один из офферов больше недоступны. Обновите поток.',
            );
          } else if (error instanceof HttpErrorResponse && error.status === 422) {
            this.error.set(
              'Не удалось сохранить офферы. Обновите поток и проверьте его настройки.',
            );
          } else if (error instanceof HttpErrorResponse && error.status === 503) {
            this.error.set(
              'Не удалось сохранить настройки редактора. Данные Keitaro могли измениться. Обновите поток перед повторным сохранением.',
            );
          } else {
            this.error.set(
              'Не удалось сохранить офферы. Изменения остались в черновике. Попробуйте ещё раз или обновите поток.',
            );
          }
        },
      });
  }

  protected refresh(confirmed = false): void {
    if (this.busy()) return;
    if (this.dirty() && !confirmed) {
      this.confirmRefresh.set(true);
      return;
    }
    this.confirmRefresh.set(false);
    this.busy.set('refresh');
    this.error.set('');
    this.success.set('');
    this.api
      .getCampaign(this.campaignId())
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.busy.set(null)),
      )
      .subscribe({
        next: (campaign) => {
          const stream = campaign.streams.find((stream) => stream.id === this.stream().id);
          if (!stream) {
            this.error.set('Поток больше не найден в кампании. Вернитесь к списку кампаний.');
            return;
          }
          this.acceptStream(stream);
          this.success.set('Данные потока обновлены.');
        },
        error: () =>
          this.error.set('Не удалось обновить поток. Проверьте подключение и попробуйте ещё раз.'),
      });
  }

  protected keepEditing(): void {
    this.confirmRefresh.set(false);
  }

  protected offerName(id: number): string {
    return this.catalog().find((offer) => offer.id === id)?.name ?? `Оффер #${id}`;
  }

  protected stateLabel(state: string | null): string {
    if (state === 'active') return 'Активен';
    if (state === 'disabled') return 'Отключён';
    return state ?? 'Не указано';
  }

  private applyChange(rows: OfferDraft[]): void {
    try {
      this.rows.set(rebalanceOffers(rows));
      this.error.set('');
      this.success.set('');
    } catch {
      this.error.set(
        'Закреплённые доли превышают 100%. Снимите закрепление перед перераспределением.',
      );
    }
  }

  private acceptStream(stream: CampaignStream): void {
    const rows = mergeOfferDrafts(this.rows(), stream.offers, stream.offer_states);
    this.rows.set(rows);
    this.confirmedRows.set(rows.map((row) => ({ ...row })));
    this.changed.emit(stream);
  }
}
