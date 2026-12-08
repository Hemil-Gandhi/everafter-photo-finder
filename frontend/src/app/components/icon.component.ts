import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export type IconName =
  | 'camera'
  | 'upload'
  | 'sparkles'
  | 'arrow-left'
  | 'arrow-right'
  | 'close'
  | 'download'
  | 'share'
  | 'copy'
  | 'check'
  | 'lock'
  | 'sun'
  | 'moon'
  | 'settings'
  | 'trash'
  | 'refresh'
  | 'heart'
  | 'image'
  | 'chevron-right'
  | 'external'
  | 'shield'
  | 'folder'
  | 'eye'
  | 'eye-off'
  | 'alert'
  | 'info'
  | 'cloud'
  | 'search'
  | 'stop'
  | 'user'
  | 'key'
  | 'wifi';

@Component({
  selector: 'app-icon',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <svg
      [attr.width]="size()"
      [attr.height]="size()"
      [attr.stroke-width]="strokeWidth()"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      @switch (name()) {
        @case ('camera') {
          <path d="M4.2 8.2h2.4l1.5-2.4h7.8l1.5 2.4h2.4a1.6 1.6 0 0 1 1.6 1.6v8a1.8 1.8 0 0 1-1.8 1.8H4.4a1.8 1.8 0 0 1-1.8-1.8v-8a1.6 1.6 0 0 1 1.6-1.6Z" />
          <circle cx="12" cy="13" r="3.3" />
        }
        @case ('upload') {
          <path d="M12 16V4.5" />
          <path d="m7.5 9 4.5-4.5L16.5 9" />
          <path d="M4 16.5v1.7A2.3 2.3 0 0 0 6.3 20.5h11.4a2.3 2.3 0 0 0 2.3-2.3v-1.7" />
        }
        @case ('sparkles') {
          <path d="M12 3.5 13.5 8l4.5 1.5-4.5 1.5L12 15.5 10.5 11 6 9.5 10.5 8 12 3.5Z" />
          <path d="m18.5 15 .8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z" />
          <path d="m5 15 .6 1.6 1.6.6-1.6.6L5 19.4l-.6-1.6-1.6-.6 1.6-.6L5 15Z" />
        }
        @case ('arrow-left') {
          <path d="M19 12H5" />
          <path d="m11 6-6 6 6 6" />
        }
        @case ('arrow-right') {
          <path d="M5 12h14" />
          <path d="m13 6 6 6-6 6" />
        }
        @case ('close') {
          <path d="m6 6 12 12" />
          <path d="M18 6 6 18" />
        }
        @case ('download') {
          <path d="M12 4v11.5" />
          <path d="m7.5 11 4.5 4.5 4.5-4.5" />
          <path d="M4.5 19.5h15" />
        }
        @case ('share') {
          <circle cx="18" cy="5.5" r="2.5" />
          <circle cx="6" cy="12" r="2.5" />
          <circle cx="18" cy="18.5" r="2.5" />
          <path d="m8.2 10.8 7.6-4" />
          <path d="m8.2 13.2 7.6 4" />
        }
        @case ('copy') {
          <rect x="8.5" y="8.5" width="11" height="11" rx="2" />
          <path d="M15.5 8.5v-2A2 2 0 0 0 13.5 4.5h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2" />
        }
        @case ('check') {
          <path d="m5 12.5 4.5 4.5L19 7.5" />
        }
        @case ('lock') {
          <rect x="5" y="10" width="14" height="10" rx="2.5" />
          <path d="M8.5 10V7.5a3.5 3.5 0 0 1 7 0V10" />
          <path d="M12 14v2.5" />
        }
        @case ('sun') {
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4" />
        }
        @case ('moon') {
          <path d="M20.2 15.2A8.5 8.5 0 0 1 8.8 3.8 8.5 8.5 0 1 0 20.2 15.2Z" />
        }
        @case ('settings') {
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-1.8 1.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-2.5V20a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1-1.8-1.8.1-.1A1.7 1.7 0 0 0 7.7 15a1.7 1.7 0 0 0-1.6-1H6v-2.5h.1a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1 1.8-1.8.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6V5h2.5v.1a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1 1.8 1.8-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v2.5h-.2a1.7 1.7 0 0 0-1.5 1.4Z" />
        }
        @case ('trash') {
          <path d="M4.5 7h15" />
          <path d="M9 7V4.8A1.3 1.3 0 0 1 10.3 3.5h3.4A1.3 1.3 0 0 1 15 4.8V7" />
          <path d="m6.5 7 .8 12a1.5 1.5 0 0 0 1.5 1.4h6.4a1.5 1.5 0 0 0 1.5-1.4l.8-12" />
          <path d="M10 11v5.5M14 11v5.5" />
        }
        @case ('refresh') {
          <path d="M20 11a8 8 0 0 0-14.7-4L3 10" />
          <path d="M3 4.5V10h5.5" />
          <path d="M4 13a8 8 0 0 0 14.7 4L21 14" />
          <path d="M21 19.5V14h-5.5" />
        }
        @case ('heart') {
          <path d="M20.4 6.6a5.1 5.1 0 0 0-7.2 0L12 7.8l-1.2-1.2a5.1 5.1 0 0 0-7.2 7.2L12 22l8.4-8.2a5.1 5.1 0 0 0 0-7.2Z" />
        }
        @case ('image') {
          <rect x="3.5" y="4.5" width="17" height="15" rx="2.5" />
          <circle cx="9" cy="10" r="1.5" />
          <path d="m4.5 17 5-5 3.5 3.5 2.5-2.5 4 4.5" />
        }
        @case ('chevron-right') {
          <path d="m9 5 7 7-7 7" />
        }
        @case ('external') {
          <path d="M14 4.5h5.5V10" />
          <path d="m19.5 4.5-8 8" />
          <path d="M19 14v4.5a1.5 1.5 0 0 1-1.5 1.5h-12A1.5 1.5 0 0 1 4 18.5v-12A1.5 1.5 0 0 1 5.5 5H10" />
        }
        @case ('shield') {
          <path d="M12 3.5 19 6v5.5c0 4.4-3 7.5-7 9-4-1.5-7-4.6-7-9V6l7-2.5Z" />
          <path d="m9 12 2 2 4-4" />
        }
        @case ('folder') {
          <path d="M3.5 7.5A2.5 2.5 0 0 1 6 5h3.3l2 2.3H18a2.5 2.5 0 0 1 2.5 2.5v6.7a2.5 2.5 0 0 1-2.5 2.5H6a2.5 2.5 0 0 1-2.5-2.5V7.5Z" />
        }
        @case ('eye') {
          <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" />
          <circle cx="12" cy="12" r="3" />
        }
        @case ('eye-off') {
          <path d="M3 3l18 18" />
          <path d="M10.6 6.2A10.5 10.5 0 0 1 12 6c6 0 9.5 6 9.5 6a17.3 17.3 0 0 1-3.2 3.8" />
          <path d="M6.2 6.8A16.4 16.4 0 0 0 2.5 12S6 18 12 18a10.7 10.7 0 0 0 4.4-1" />
          <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
        }
        @case ('alert') {
          <path d="M12 3.5 21.5 20h-19L12 3.5Z" />
          <path d="M12 9v4.5" />
          <path d="M12 17h.01" />
        }
        @case ('info') {
          <circle cx="12" cy="12" r="9" />
          <path d="M12 11v5.5" />
          <path d="M12 7.5h.01" />
        }
        @case ('cloud') {
          <path d="M7 18.5h10a4 4 0 0 0 .7-7.9A6 6 0 0 0 6.2 9.4 4.6 4.6 0 0 0 7 18.5Z" />
        }
        @case ('search') {
          <circle cx="11" cy="11" r="6.5" />
          <path d="m16 16 4.5 4.5" />
        }
        @case ('stop') {
          <rect x="6" y="6" width="12" height="12" rx="2" />
        }
        @case ('user') {
          <circle cx="12" cy="8" r="4" />
          <path d="M4.5 20.5a7.5 7.5 0 0 1 15 0" />
        }
        @case ('key') {
          <circle cx="8" cy="15.5" r="4" />
          <path d="m11 12.5 8.5-8.5" />
          <path d="m15 5 4 4" />
          <path d="m12.5 8.5 3 3" />
        }
        @case ('wifi') {
          <path d="M3.5 8.5a13 13 0 0 1 17 0" />
          <path d="M6.5 12a8.5 8.5 0 0 1 11 0" />
          <path d="M9.5 15.5a3.8 3.8 0 0 1 5 0" />
          <path d="M12 19h.01" />
        }
      }
    </svg>
  `,
  styles: [
    `
      :host {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex: 0 0 auto;
      }
    `,
  ],
})
export class IconComponent {
  readonly name = input.required<IconName>();
  readonly size = input<number>(20);
  readonly strokeWidth = input<number>(1.8);
}
