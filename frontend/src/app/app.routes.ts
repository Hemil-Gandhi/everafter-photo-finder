import { Routes } from '@angular/router';
import { authGuard, homeGuard, publicOnlyGuard } from './core/guards';

export const routes: Routes = [
  {
    path: 'unlock',
    loadComponent: () =>
      import('./components/pin/pin.component').then((m) => m.PinComponent),
    canActivate: [publicOnlyGuard],
    title: 'Unlock · Everafter',
  },
  {
    path: 'setup',
    loadComponent: () =>
      import('./components/setup/setup.component').then((m) => m.SetupComponent),
    canActivate: [authGuard],
    title: 'Setup · Everafter',
  },
  {
    path: 'home',
    loadComponent: () =>
      import('./components/home/home.component').then((m) => m.HomeComponent),
    canActivate: [homeGuard],
    title: 'Everafter · Family Photo Finder',
  },
  {
    path: 'results',
    loadComponent: () =>
      import('./components/results/results.component').then(
        (m) => m.ResultsComponent,
      ),
    canActivate: [authGuard],
    title: 'Your photos · Everafter',
  },
  { path: '', pathMatch: 'full', redirectTo: 'home' },
  { path: '**', redirectTo: 'home' },
];
