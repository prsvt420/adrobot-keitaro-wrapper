import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'campaigns/new' },
  {
    path: 'campaigns',
    title: 'Кампании',
    loadComponent: () =>
      import('./features/campaigns/campaigns').then((module) => module.Campaigns),
  },
  {
    path: 'campaigns/new',
    title: 'Создание кампании',
    loadComponent: () =>
      import('./features/campaigns/create-campaign').then((module) => module.CreateCampaign),
  },
  {
    path: 'campaigns/:id',
    title: 'Просмотр кампании',
    loadComponent: () =>
      import('./features/campaigns/campaign-details').then((module) => module.CampaignDetailsPage),
  },
  { path: '**', redirectTo: 'campaigns/new' },
];
