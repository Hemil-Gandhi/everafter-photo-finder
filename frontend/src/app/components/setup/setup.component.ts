import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { MatDialog } from '@angular/material/dialog';
import { MatSnackBar } from '@angular/material/snack-bar';
import { Router, RouterLink } from '@angular/router';
import { finalize, switchMap } from 'rxjs';
import { ApiService, parseApiError } from '../../core/api.service';
import { SessionService } from '../../core/session.service';
import { ConfirmDialogComponent } from '../confirm-dialog/confirm-dialog.component';
import { FooterComponent } from '../footer/footer.component';
import { HeaderComponent } from '../header/header.component';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-setup',
  standalone: true,
  imports: [HeaderComponent, FooterComponent, IconComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './setup.component.html',
  styleUrl: './setup.component.scss',
})
export class SetupComponent {
  private readonly api = inject(ApiService);
  private readonly dialog = inject(MatDialog);
  private readonly snackBar = inject(MatSnackBar);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  readonly session = inject(SessionService);

  readonly state = this.session.state;
  readonly account = computed(
    () => this.state()?.setup.service_account ?? null,
  );
  readonly folder = computed(() => this.state()?.setup.folder ?? null);
  readonly photos = computed(() => this.state()?.photos ?? null);
  readonly scan = computed(() => this.state()?.scan ?? null);
  readonly models = computed(() => this.state()?.models ?? null);
  readonly thresholds = computed(() => this.state()?.thresholds ?? null);
  readonly lastScan = computed(() => this.state()?.last_scan ?? null);

  readonly accountReady = computed(
    () => this.account()?.configured === true,
  );
  readonly accountManaged = computed(
    () => this.account()?.managed_by_env === true,
  );
  readonly scanRunning = computed(() => this.scan()?.running === true);
  readonly readyCount = computed(() => this.photos()?.ready ?? 0);
  readonly pendingCount = computed(
    () => (this.photos()?.pending ?? 0) + (this.photos()?.processing ?? 0),
  );
  readonly failedCount = computed(() => this.photos()?.failed ?? 0);
  readonly totalCount = computed(() => this.photos()?.total ?? 0);
  readonly faceCount = computed(() => this.photos()?.faces ?? 0);
  readonly setupComplete = computed(() => this.state()?.setup.complete === true);
  readonly canScan = computed(
    () => this.accountReady() && this.folder() !== null && !this.scanRunning(),
  );
  readonly scanPercent = computed(() => {
    const scan = this.scan();
    if (!scan || scan.total === 0) return 0;
    return Math.min(
      100,
      Math.round(((scan.done + scan.failed) / scan.total) * 100),
    );
  });
  readonly scanPhaseLabel = computed(() => {
    const scan = this.scan();
    if (!scan) return 'Not started';
    if (scan.running) {
      return scan.phase === 'listing' ? 'Reading the folder' : 'Scanning photos';
    }
    if (scan.phase === 'done') return 'Scan complete';
    if (scan.phase === 'cancelled') return 'Scan stopped';
    if (scan.phase === 'failed') return 'Scan failed';
    return 'Not started';
  });
  readonly scanPercentLabel = computed(() => `${this.scanPercent()}%`);

  readonly folderUrl = signal('');
  readonly uploading = signal(false);
  readonly connectingFolder = signal(false);
  readonly startingScan = signal(false);
  readonly cancellingScan = signal(false);
  readonly deletingData = signal(false);
  readonly removingAccount = signal(false);
  readonly draggingKey = signal(false);
  readonly error = signal<string | null>(null);
  readonly accountError = signal<string | null>(null);
  readonly folderError = signal<string | null>(null);

  constructor() {
    const current = this.folder();
    if (current) {
      this.folderUrl.set(current.url);
    }
  }

  onKeyDrop(event: DragEvent): void {
    event.preventDefault();
    this.draggingKey.set(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) this.uploadKey(file);
  }

  onKeySelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (file) this.uploadKey(file);
  }

  uploadKey(file: File): void {
    if (this.uploading()) return;
    this.accountError.set(null);
    if (!/\.json$/i.test(file.name) && file.type !== 'application/json') {
      this.accountError.set('Choose the downloaded JSON key file.');
      return;
    }
    this.uploading.set(true);
    this.api
      .uploadServiceAccount(file)
      .pipe(
        switchMap(() => this.session.loadState()),
        finalize(() => this.uploading.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          this.notify('Service account connected');
          if (this.folder()) {
            this.folderUrl.set(this.folder()?.url ?? '');
          }
        },
        error: (failure: unknown) => {
          this.accountError.set(parseApiError(failure).message);
        },
      });
  }

  async copyEmail(): Promise<void> {
    const email = this.account()?.email;
    if (!email) return;
    try {
      await navigator.clipboard.writeText(email);
      this.notify('Service account email copied');
    } catch {
      this.notify('Could not copy the email', 'Dismiss');
    }
  }

  confirmRemoveAccount(): void {
    if (this.removingAccount()) return;
    const ref = this.dialog.open<ConfirmDialogComponent, unknown, boolean>(
      ConfirmDialogComponent,
      {
        data: {
          title: 'Remove this service account?',
          message:
            'The album will lose access to Google Drive until you add a key again. Photos already scanned stay on this server.',
          confirmLabel: 'Remove key',
          danger: true,
        },
        panelClass: 'confirm-dialog',
      },
    );

    ref
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.removingAccount.set(true);
        this.api
          .deleteServiceAccount()
          .pipe(
            switchMap(() => this.session.loadState()),
            finalize(() => this.removingAccount.set(false)),
            takeUntilDestroyed(this.destroyRef),
          )
          .subscribe({
            next: () => this.notify('Service account removed'),
            error: (failure: unknown) =>
              this.accountError.set(parseApiError(failure).message),
          });
      });
  }

  connectFolder(event: Event): void {
    event.preventDefault();
    if (this.connectingFolder()) return;
    const url = this.folderUrl().trim();
    if (!url) {
      this.folderError.set('Paste the Google Drive folder link first.');
      return;
    }
    this.folderError.set(null);
    this.connectingFolder.set(true);
    this.api
      .connectFolder(url)
      .pipe(
        switchMap(() => this.session.loadState()),
        finalize(() => this.connectingFolder.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => this.notify('Family folder connected'),
        error: (failure: unknown) => {
          this.folderError.set(parseApiError(failure).message);
        },
      });
  }

  startScan(retryFailed = false): void {
    if (this.startingScan() || this.scanRunning()) return;
    this.error.set(null);
    this.startingScan.set(true);
    this.api
      .startScan(retryFailed)
      .pipe(
        switchMap(() => this.session.loadState()),
        finalize(() => this.startingScan.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => this.notify('Scan started'),
        error: (failure: unknown) => {
          this.error.set(parseApiError(failure).message);
        },
      });
  }

  cancelScan(): void {
    if (this.cancellingScan()) return;
    this.cancellingScan.set(true);
    this.api
      .cancelScan()
      .pipe(
        switchMap(() => this.session.loadState()),
        finalize(() => this.cancellingScan.set(false)),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => this.notify('Stopping after the current photo'),
        error: (failure: unknown) => this.error.set(parseApiError(failure).message),
      });
  }

  confirmDeleteFaceData(): void {
    if (this.deletingData()) return;
    const ref = this.dialog.open<ConfirmDialogComponent, unknown, boolean>(
      ConfirmDialogComponent,
      {
        data: {
          title: 'Delete all face data?',
          message:
            'This removes every face embedding, thumbnail, and preview from this server. Your original photos in Google Drive are never touched. The next scan will start from the beginning.',
          confirmLabel: 'Delete face data',
          danger: true,
        },
        panelClass: 'confirm-dialog',
      },
    );

    ref
      .afterClosed()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((confirmed) => {
        if (!confirmed) return;
        this.deletingData.set(true);
        this.api
          .deleteFaceData()
          .pipe(
            switchMap(() => this.session.loadState()),
            finalize(() => this.deletingData.set(false)),
            takeUntilDestroyed(this.destroyRef),
          )
          .subscribe({
            next: () => this.notify('Face data deleted'),
            error: (failure: unknown) =>
              this.error.set(parseApiError(failure).message),
          });
      });
  }

  goHome(): void {
    void this.router.navigateByUrl('/home');
  }

  formatDate(value: string | null | undefined): string {
    if (!value) return 'Never';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(date);
  }

  private notify(message: string, action = 'OK'): void {
    this.snackBar.open(message, action, {
      duration: 3200,
      horizontalPosition: 'center',
      verticalPosition: 'bottom',
    });
  }
}
