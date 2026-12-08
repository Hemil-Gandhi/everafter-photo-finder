import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs';
import { SessionService } from '../core/session.service';

export const authGuard: CanActivateFn = () => {
  const session = inject(SessionService);
  const router = inject(Router);
  if (session.authed()) {
    return true;
  }
  return session
    .bootstrap()
    .pipe(map(() => (session.authed() ? true : router.createUrlTree(['/unlock']))));
};

export const homeGuard: CanActivateFn = () => {
  const session = inject(SessionService);
  const router = inject(Router);

  const decide = () => {
    if (!session.authed()) {
      return router.createUrlTree(['/unlock']);
    }
    if (!session.setupComplete()) {
      return router.createUrlTree(['/setup']);
    }
    return true;
  };

  if (session.authed() || session.bootstrapped()) {
    return decide();
  }
  return session.bootstrap().pipe(map(decide));
};

export const publicOnlyGuard: CanActivateFn = () => {
  const session = inject(SessionService);
  const router = inject(Router);

  const decide = () => {
    if (!session.authed()) {
      return true;
    }
    return router.createUrlTree([
      session.setupComplete() ? '/home' : '/setup',
    ]);
  };

  if (session.authed() || session.bootstrapped()) {
    return decide();
  }
  return session.bootstrap().pipe(map(decide));
};
