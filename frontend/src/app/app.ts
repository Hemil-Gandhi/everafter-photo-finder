import { Component, DestroyRef, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { catchError, EMPTY, filter, switchMap, timer } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ApiService } from './core/api.service';
import { SessionService } from './core/session.service';
import { ThemeService } from './core/theme.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly api = inject(ApiService);
  private readonly session = inject(SessionService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly theme = inject(ThemeService);

  constructor() {
    // Keep scan progress and photo counts fresh while the album is open.
    timer(0, 4000)
      .pipe(
        filter(() => this.session.authed()),
        filter(() => document.visibilityState === 'visible'),
        switchMap(() =>
          this.api.scanStatus().pipe(catchError(() => EMPTY)),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ scan, photos }) => this.session.applyScan(scan, photos));
  }
}
