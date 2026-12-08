import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { IconComponent } from '../icon.component';

export interface ConfirmDialogData {
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
}

@Component({
  selector: 'app-confirm-dialog',
  standalone: true,
  imports: [MatDialogModule, MatButtonModule, IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="confirm">
      <div class="confirm__icon" [class.confirm__icon--danger]="data.danger">
        <app-icon [name]="data.danger ? 'alert' : 'info'" [size]="22" />
      </div>
      <h2 mat-dialog-title>{{ data.title }}</h2>
      <mat-dialog-content>
        <p>{{ data.message }}</p>
      </mat-dialog-content>
      <mat-dialog-actions align="end">
        <button type="button" mat-button [mat-dialog-close]="false">
          {{ data.cancelLabel || 'Cancel' }}
        </button>
        <button
          type="button"
          mat-flat-button
          [color]="data.danger ? 'warn' : 'primary'"
          [mat-dialog-close]="true"
          cdkFocusInitial
        >
          {{ data.confirmLabel || 'Continue' }}
        </button>
      </mat-dialog-actions>
    </div>
  `,
  styles: [
    `
      .confirm {
        padding: 26px 26px 18px;
      }

      .confirm__icon {
        display: grid;
        place-items: center;
        width: 46px;
        height: 46px;
        margin-bottom: 18px;
        border-radius: 50%;
        background: color-mix(in srgb, var(--gold) 12%, transparent);
        color: var(--gold);
      }

      .confirm__icon--danger {
        background: var(--danger-bg);
        color: var(--danger);
      }

      h2 {
        padding: 0;
        font-family: var(--font-serif);
        font-size: 1.7rem;
        font-weight: 600;
        line-height: 1.1;
      }

      p {
        margin-top: 8px;
        color: var(--ink-soft);
        font-size: 0.88rem;
        line-height: 1.65;
      }

      mat-dialog-actions {
        gap: 8px;
        padding-top: 8px;
      }
    `,
  ],
})
export class ConfirmDialogComponent {
  readonly dialogRef = inject(MatDialogRef<ConfirmDialogComponent, boolean>);
  readonly data = inject<ConfirmDialogData>(MAT_DIALOG_DATA);
}
