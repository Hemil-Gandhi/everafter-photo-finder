import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';
import { ApiService, parseApiError } from '../../core/api.service';
import { ResultStore } from '../../core/result-store.service';
import { prepareSelfie } from '../../core/selfie';
import { SessionService } from '../../core/session.service';
import { FooterComponent } from '../footer/footer.component';
import { HeaderComponent } from '../header/header.component';
import { IconComponent } from '../icon.component';
import { SearchingComponent } from '../searching/searching.component';

const MAX_SELFIE_BYTES = 15 * 1024 * 1024;

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [
    RouterLink,
    HeaderComponent,
    FooterComponent,
    IconComponent,
    SearchingComponent,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './home.component.html',
  styleUrl: './home.component.scss',
})
export class HomeComponent {
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly results = inject(ResultStore);
  readonly session = inject(SessionService);

  readonly selectedFile = signal<File | null>(null);
  readonly previewUrl = signal<string | null>(null);
  readonly dragActive = signal(false);
  readonly searching = signal(false);
  readonly error = signal<string | null>(null);
  readonly errorCode = signal<string | null>(null);

  readonly folder = computed(() => this.session.state()?.setup.folder ?? null);
  readonly photos = computed(() => this.session.state()?.photos ?? null);
  readonly scan = computed(() => this.session.state()?.scan ?? null);
  readonly models = computed(() => this.session.state()?.models ?? null);
  readonly readyCount = computed(() => this.photos()?.ready ?? 0);
  readonly faceCount = computed(() => this.photos()?.faces ?? 0);
  readonly failedCount = computed(() => this.photos()?.failed ?? 0);
  readonly scanRunning = computed(() => this.scan()?.running === true);
  readonly pendingCount = computed(() => this.photos()?.pending ?? 0);
  readonly showScanBanner = computed(
    () => this.scanRunning() || this.pendingCount() > 0,
  );
  readonly scanPercent = computed(() => {
    const scan = this.scan();
    if (!scan || scan.total === 0) return 0;
    return Math.min(
      100,
      Math.round(((scan.done + scan.failed) / scan.total) * 100),
    );
  });
  readonly scanLabel = computed(() => {
    const scan = this.scan();
    if (!scan) return '';
    if (scan.running) {
      return scan.message || 'Scanning the family album…';
    }
    if (this.pendingCount() > 0) {
      return `${this.pendingCount()} photo${
        this.pendingCount() === 1 ? '' : 's'
      } waiting to be scanned`;
    }
    return scan.message;
  });

  constructor() {
    this.destroyRef.onDestroy(() => this.releasePreview());
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) this.acceptFile(file);
  }

  onDragOver(event: DragEvent): void {
    event.preventDefault();
    this.dragActive.set(true);
  }

  onDragLeave(event: DragEvent): void {
    event.preventDefault();
    this.dragActive.set(false);
  }

  onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragActive.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) this.acceptFile(file);
  }

  private acceptFile(file: File): void {
    this.error.set(null);
    this.errorCode.set(null);
    const typeOk = file.type.startsWith('image/');
    const extOk = /\.(jpe?g|png|webp|heic|heif)$/i.test(file.name || '');
    if (!typeOk && !extOk) {
      this.error.set('Please choose a photo (JPG, PNG, WEBP, HEIC or HEIF).');
      return;
    }
    if (file.size > MAX_SELFIE_BYTES) {
      this.error.set('That photo is over 15 MB. Please choose a smaller one.');
      return;
    }
    this.releasePreview();
    this.selectedFile.set(file);
    this.previewUrl.set(URL.createObjectURL(file));
  }

  clearSelection(): void {
    this.releasePreview();
    this.selectedFile.set(null);
    this.previewUrl.set(null);
    this.error.set(null);
    this.errorCode.set(null);
  }

  search(): void {
    const file = this.selectedFile();
    if (!file || this.searching()) return;
    this.error.set(null);
    this.errorCode.set(null);
    this.searching.set(true);
    void this.performSearch(file);
  }

  private async performSearch(file: File): Promise<void> {
    const upload = await prepareSelfie(file);

    this.api
      .search(upload)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.searching.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.results.save(result);
          void this.router.navigateByUrl('/results');
        },
        error: (failure: unknown) => {
          const parsed = parseApiError(failure);
          if (parsed.status === 401) {
            this.session.clear();
            void this.router.navigateByUrl('/unlock');
            return;
          }
          this.errorCode.set(parsed.code);
          this.error.set(parsed.message);
        },
      });
  }

  private releasePreview(): void {
    const current = this.previewUrl();
    if (current) {
      URL.revokeObjectURL(current);
    }
  }
}
