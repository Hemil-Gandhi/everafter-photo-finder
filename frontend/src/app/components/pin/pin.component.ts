import {
  AfterViewInit,
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { Router } from '@angular/router';
import { finalize } from 'rxjs';
import { parseApiError } from '../../core/api.service';
import { SessionService } from '../../core/session.service';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-pin',
  standalone: true,
  imports: [IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './pin.component.html',
  styleUrl: './pin.component.scss',
})
export class PinComponent implements AfterViewInit {
  readonly session = inject(SessionService);
  private readonly router = inject(Router);

  readonly pinInput = viewChild<ElementRef<HTMLInputElement>>('pinInput');
  readonly pin = signal('');
  readonly showPin = signal(false);
  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly firstVisit = computed(() => !this.session.pinSet());
  readonly canSubmit = computed(
    () => this.pin().length >= 4 && !this.loading(),
  );

  ngAfterViewInit(): void {
    this.pinInput()?.nativeElement.focus();
  }

  onPinInput(event: Event): void {
    const input = event.target as HTMLInputElement;
    const cleaned = input.value.replace(/\D/g, '').slice(0, 12);
    if (input.value !== cleaned) {
      input.value = cleaned;
    }
    this.pin.set(cleaned);
    this.error.set(null);
  }

  submit(event: Event): void {
    event.preventDefault();
    if (!this.canSubmit()) return;
    this.error.set(null);
    this.loading.set(true);

    this.session
      .login(this.pin())
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (response) => {
          void this.router.navigateByUrl(
            response.needs_setup ? '/setup' : '/home',
          );
        },
        error: (failure: unknown) => {
          const parsed = parseApiError(failure);
          let message = parsed.message;
          if (
            parsed.code === 'wrong_pin' &&
            parsed.attemptsLeft !== undefined
          ) {
            message += ` ${parsed.attemptsLeft} ${
              parsed.attemptsLeft === 1 ? 'try' : 'tries'
            } left.`;
          }
          this.error.set(message);
          this.pin.set('');
          const input = this.pinInput()?.nativeElement;
          if (input) {
            input.value = '';
            input.focus();
          }
        },
      });
  }

  retryServer(): void {
    this.loading.set(true);
    this.error.set(null);
    this.session
      .retryBootstrap()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe(() => {
        if (this.session.authed()) {
          void this.router.navigateByUrl(
            this.session.setupComplete() ? '/home' : '/setup',
          );
        }
      });
  }
}
