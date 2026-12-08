import {
  ChangeDetectionStrategy,
  Component,
  HostListener,
  inject,
  input,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { SessionService } from '../../core/session.service';
import { ThemeService } from '../../core/theme.service';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-header',
  standalone: true,
  imports: [RouterLink, IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <header
      class="app-header"
      [class.is-scrolled]="scrolled()"
      [class.is-solid]="solid()"
    >
      <div class="container app-header__inner">
        @if (showBack()) {
          <a
            class="btn btn-icon"
            routerLink="/home"
            aria-label="Back to the album"
            title="Back to the album"
          >
            <app-icon name="arrow-left" [size]="18" />
          </a>
        }

        <a class="brand" routerLink="/home" aria-label="Everafter home">
          <span class="brand__mark">E</span>
          <span>
            <span class="brand__word">Everafter</span>
            <span class="brand__sub">Family photo finder</span>
          </span>
        </a>

        <div class="header-actions">
          <button
            type="button"
            class="btn btn-icon"
            (click)="theme.toggle()"
            [attr.aria-label]="theme.isDark() ? 'Use light theme' : 'Use dark theme'"
            [title]="theme.isDark() ? 'Light theme' : 'Dark theme'"
          >
            <app-icon [name]="theme.isDark() ? 'sun' : 'moon'" [size]="17" />
          </button>

          @if (showSetup()) {
            <a
              class="btn btn-icon"
              routerLink="/setup"
              aria-label="Album setup"
              title="Album setup"
            >
              <app-icon name="settings" [size]="17" />
            </a>
          }

          <button
            type="button"
            class="btn btn-icon"
            (click)="lock()"
            aria-label="Lock the album"
            title="Lock the album"
          >
            <app-icon name="lock" [size]="17" />
          </button>
        </div>
      </div>
    </header>
  `,
  styles: [
    `
      :host {
        display: contents;
      }
    `,
  ],
})
export class HeaderComponent {
  readonly theme = inject(ThemeService);
  private readonly session = inject(SessionService);
  private readonly router = inject(Router);

  readonly showBack = input(false);
  readonly showSetup = input(true);
  readonly solid = input(false);
  readonly scrolled = signal(false);

  @HostListener('window:scroll')
  onScroll(): void {
    this.scrolled.set(window.scrollY > 8);
  }

  lock(): void {
    this.session.logout();
    void this.router.navigateByUrl('/unlock');
  }
}
