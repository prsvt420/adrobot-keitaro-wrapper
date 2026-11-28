import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';

export interface Offer {
  id: number;
  name: string;
}

export interface CreateCampaignRequest {
  campaign_name: string;
  geo_country: string;
  offer_id: number;
}

export interface Campaign {
  id: number;
  name: string;
  alias: string | null;
}

export interface CampaignOffer {
  offer_id: number;
  share: number;
  state: string | null;
}

export interface CampaignStream {
  id: number;
  name: string;
  type: string | null;
  state: string | null;
  position: number | null;
  schema?: string | null;
  offers: CampaignOffer[];
  offer_states?: StreamOfferState[];
}

export interface StreamOfferState {
  offer_id: number;
  pinned: boolean;
  removed: boolean;
}

export interface CampaignDetails extends Campaign {
  streams: CampaignStream[];
}

@Injectable({ providedIn: 'root' })
export class CampaignApi {
  private readonly http = inject(HttpClient);

  getOffers() {
    return this.http.get<Offer[]>('/api/v1/offers');
  }

  getCampaigns(offset = 0, limit = 21) {
    return this.http.get<Campaign[]>('/api/v1/campaigns', {
      params: { offset, limit },
    });
  }

  getCampaign(id: number) {
    return this.http.get<CampaignDetails>(`/api/v1/campaigns/${id}`);
  }

  updateStreamOffers(
    campaignId: number,
    streamId: number,
    offers: { offer_id: number; share: number }[],
    offerStates?: StreamOfferState[],
  ) {
    return this.http.put<CampaignStream>(
      `/api/v1/campaigns/${campaignId}/streams/${streamId}/offers`,
      offerStates === undefined ? { offers } : { offers, offer_states: offerStates },
    );
  }

  createCampaign(request: CreateCampaignRequest) {
    return this.http.post<Campaign>('/api/v1/campaigns', request);
  }
}
