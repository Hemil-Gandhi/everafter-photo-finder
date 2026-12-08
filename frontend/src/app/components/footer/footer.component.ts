import { ChangeDetectionStrategy, Component } from '@angular/core';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-footer',
  standalone: true,
  imports: [IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <footer class="site-footer">
      <div class="container footer">
        <span class="footer__brand">
          <span class="brand__mark" style="width: 28px; height: 28px; font-size: 1rem">E</span>
          Everafter
        </span>
        <span class="footer__note">
          <app-icon name="shield" [size]="13" />
          Selfies are never saved · face data stays on your server
        </span>
        <span class="footer__note">Made for the family · {{ year }}</span>
      </div>
    </footer>
  `,
  styles: [
    `
      .site-footer {
        margin-top: auto;
      }

      .footer__note {
        display: inline-flex;
        align-items: center;
        gap: 6px;
      }
    `,
  ],
})
export class FooterComponent {
  readonly year = new Date().getFullYear();
}
