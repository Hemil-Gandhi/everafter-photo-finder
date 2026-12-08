import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  HostListener,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatSnackBar } from '@angular/material/snack-bar';
import { finalize } from 'rxjs';
import { ApiService, parseApiError } from '../../core/api.service';
import { ResultPhoto } from '../../core/models';
import { ResultStore } from '../../core/result-store.service';
import { SessionService } from '../../core/session.service';
import { FooterComponent } from '../footer/footer.component';
import { HeaderComponent } from '../header/header.component';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-results',
  standalone: true,
  imports: [HeaderComponent, FooterComponent, IconComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './results.component.html',
  styleUrl: './results.component.scss',
})
export class ResultsComponent {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);
  private readonly snackBar = inject(MatSnackBar);
  private readonly destroyRef = inject(DestroyRef);
  readonly results = inject(ResultStore);
  readonly session = inject(SessionService);

  readonly result = this.results.result;
  readonly matches = computed(() => this.result()?.matches ?? []);
  readonly maybe = computed(() => this.result()?.maybe ?? []);
  readonly counts = computed(() => this.result()?.counts ?? null);
  readonly incomplete = computed(() => this.result()?.incomplete === true);
  readonly matchCount = computed(() => this.matches().length);
  readonly totalCount = computed(
    () => this.matches().length + this.maybe().length,
  );

  readonly selectMode = signal(false);
  readonly selected = signal<Set<number>>(new Set());
  readonly downloading = signal(false);
  readonly lightboxIndex = signal<number | null>(null);
  readonly showMaybe = signal(true);

  readonly selectedCount = computed(() => this.selected().size);
  readonly allSelected = computed(
    () =>
      this.totalCount() > 0 && this.selected().size === this.totalCount(),
  );
  readonly lightboxPhoto = computed<ResultPhoto | null>(() => {
    const index = this.lightboxIndex();
    if (index === null) return null;
    return this.allPhotos()[index] ?? null;
  });
  readonly allPhotos = computed<ResultPhoto[]>(() => [
    ...this.matches(),
    ...this.maybe(),
  ]);

  constructor() {
    if (!this.result()) {
      void this.router.navigateByUrl('/home');
    }
  }

  toggleSelectMode(): void {
    if (this.selectMode()) {
      this.selectMode.set(false);
      this.selected.set(new Set());
    } else {
      this.selectMode.set(true);
    }
  }

  isSelected(id: number): boolean {
    return this.selected().has(id);
  }

  togglePhoto(photo: ResultPhoto, event: Event): void {
    event.stopPropagation();
    if (!this.selectMode()) {
      this.openLightbox(photo);
      return;
    }
    const next = new Set(this.selected());
    if (next.has(photo.id)) {
      next.delete(photo.id);
    } else {
      next.add(photo.id);
    }
    this.selected.set(next);
  }

  toggleAll(): void {
    if (this.allSelected()) {
      this.selected.set(new Set());
      return;
    }
    this.selected.set(new Set(this.allPhotos().map((photo) => photo.id)));
  }

  openLightbox(photo: ResultPhoto): void {
    const index = this.allPhotos().findIndex((item) => item.id === photo.id);
    if (index >= 0) {
      this.lightboxIndex.set(index);
      this.lockScroll(true);
    }
  }

  closeLightbox(): void {
    this.lightboxIndex.set(null);
    this.lockScroll(false);
  }

  nextPhoto(): void {
    const index = this.lightboxIndex();
    if (index === null) return;
    const next = (index + 1) % this.allPhotos().length;
    this.lightboxIndex.set(next);
  }

  previousPhoto(): void {
    const index = this.lightboxIndex();
    if (index === null) return;
    const total = this.allPhotos().length;
    this.lightboxIndex.set((index - 1 + total) % total);
  }

  downloadPhoto(photo: ResultPhoto, event?: Event): void {
    event?.stopPropagation();
    const anchor = document.createElement('a');
    anchor.href = this.api.photoDownloadUrl(photo.id);
    anchor.download = photo.name;
    anchor.rel = 'noopener';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  }

  downloadSelected(): void {
    const ids = [...this.selected()];
    if (ids.length === 0 || this.downloading()) return;
    this.downloading.set(true);
    this.api
      .zip(ids)
      .pipe(
        finalize(() => this.downloading.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: ({ url, count }) => {
          window.location.href = url;
          this.notify(`Preparing ${count} photo${count === 1 ? '' : 's'}…`);
        },
        error: (failure: unknown) => {
          this.notify(parseApiError(failure).message, 'Dismiss');
        },
      });
  }

  downloadAll(): void {
    const ids = this.matches().map((photo) => photo.id);
    if (ids.length === 0 || this.downloading()) return;
    this.downloading.set(true);
    this.api
      .zip(ids)
      .pipe(
        finalize(() => this.downloading.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: ({ url, count }) => {
          window.location.href = url;
          this.notify(`Preparing ${count} photo${count === 1 ? '' : 's'}…`);
        },
        error: (failure: unknown) => {
          this.notify(parseApiError(failure).message, 'Dismiss');
        },
      });
  }

  async share(): Promise<void> {
    const url = window.location.origin;
    const text = 'The family album — find every photo you are in.';
    if (navigator.share) {
      try {
        await navigator.share({ title: 'Everafter', text, url });
        return;
      } catch {
        // Falling back to the clipboard is fine when sharing is cancelled.
      }
    }
    try {
      await navigator.clipboard.writeText(url);
      this.notify('Album link copied');
    } catch {
      this.notify('Could not copy the link', 'Dismiss');
    }
  }

  startOver(): void {
    this.results.clear();
    void this.router.navigateByUrl('/home');
  }

  scoreLabel(photo: ResultPhoto): string {
    const percent = Math.round(Math.max(0, Math.min(1, photo.score)) * 100);
    return `${percent}% match`;
  }

  @HostListener('document:keydown', ['$event'])
  onKeydown(event: KeyboardEvent): void {
    if (this.lightboxIndex() === null) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      this.closeLightbox();
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      this.nextPhoto();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      this.previousPhoto();
    }
  }

  private lockScroll(locked: boolean): void {
    document.body.style.overflow = locked ? 'hidden' : '';
  }

  private notify(message: string, action = 'OK'): void {
    this.snackBar.open(message, action, {
      duration: 3600,
      horizontalPosition: 'center',
      verticalPosition: 'bottom',
    });
  }
}
