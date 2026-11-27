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

@Injectable({ providedIn: 'root' })
export class CampaignApi {
  private readonly http = inject(HttpClient);

  getOffers() {
    return this.http.get<Offer[]>('/api/v1/offers');
  }

  createCampaign(request: CreateCampaignRequest) {
    return this.http.post<Campaign>('/api/v1/campaigns', request);
  }
}
