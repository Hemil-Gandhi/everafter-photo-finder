import { computed, inject, Injectable, signal } from '@angular/core';
import { catchError, finalize, map, Observable, of, shareReplay, switchMap, tap } from 'rxjs';
import { ApiService, parseApiError } from './api.service';
import { AppStateData, LoginResponse, PhotoStats, ScanState } from './models';
import { ResultStore } from './result-store.service';

@Injectable({ providedIn: 'root' })
export class SessionService {
  private readonly api = inject(ApiService);
  private readonly results = inject(ResultStore);

  readonly authed = signal(false);
  readonly pinSet = signal(true);
  readonly state = signal<AppStateData | null>(null);
  readonly bootstrapped = signal(false);
  readonly bootError = signal<string | null>(null);

  readonly setupComplete = computed(() => this.state()?.setup.complete === true);
  readonly photos = computed(() => this.state()?.photos ?? null);
  readonly scan = computed(() => this.state()?.scan ?? null);

  private bootstrap$: Observable<void> | null = null;

  bootstrap(): Observable<void> {
    if (this.bootstrap$) {
      return this.bootstrap$;
    }

    this.bootstrap$ = this.api.status().pipe(
      tap((status) => this.pinSet.set(status.pin_set)),
      switchMap((status) => {
        if (!status.pin_set) {
          this.authed.set(false);
          return of(null);
        }
        return this.api.appState().pipe(
          tap((state) => {
            this.state.set(state);
            this.authed.set(true);
            this.bootError.set(null);
          }),
          catchError((error: unknown) => {
            this.authed.set(false);
            if (parseApiError(error).status !== 401) {
              this.bootError.set(parseApiError(error).message);
            }
            return of(null);
          }),
        );
      }),
      catchError((error: unknown) => {
        this.authed.set(false);
        this.bootError.set(parseApiError(error).message);
        return of(null);
      }),
      finalize(() => this.bootstrapped.set(true)),
      map(() => undefined),
      shareReplay(1),
    );

    return this.bootstrap$;
  }

  retryBootstrap(): Observable<void> {
    this.bootstrap$ = null;
    this.bootstrapped.set(false);
    this.bootError.set(null);
    return this.bootstrap();
  }

  login(pin: string): Observable<LoginResponse> {
    return this.api.login(pin).pipe(
      tap(() => {
        this.pinSet.set(true);
        this.authed.set(true);
        this.bootError.set(null);
      }),
      switchMap((response) =>
        this.api.appState().pipe(
          tap((state) => this.state.set(state)),
          map(() => response),
          catchError((error: unknown) => {
            this.bootError.set(parseApiError(error).message);
            return of(response);
          }),
        ),
      ),
    );
  }

  loadState(): Observable<AppStateData> {
    return this.api.appState().pipe(
      tap((state) => {
        this.state.set(state);
        this.authed.set(true);
        this.bootError.set(null);
      }),
    );
  }

  applyScan(scan: ScanState, photos: PhotoStats): void {
    const state = this.state();
    if (!state) return;
    this.state.set({ ...state, scan, photos });
  }

  logout(): void {
    this.api
      .logout()
      .pipe(catchError(() => of({ ok: true })))
      .subscribe();
    this.clear();
  }

  clear(): void {
    this.authed.set(false);
    this.state.set(null);
    this.bootError.set(null);
    this.results.clear();
    this.bootstrap$ = null;
  }
}
