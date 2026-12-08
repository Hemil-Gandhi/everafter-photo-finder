import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { IconComponent } from '../icon.component';

@Component({
  selector: 'app-searching',
  standalone: true,
  imports: [IconComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (visible()) {
      <div class="searching" role="status" aria-live="polite">
        <div class="searching__halo searching__halo--one"></div>
        <div class="searching__halo searching__halo--two"></div>
        <div class="searching__halo searching__halo--three"></div>

        <div class="searching__content">
          <div class="searching__mark">
            <app-icon name="heart" [size]="26" />
          </div>
          <span class="searching__eyebrow">One moment</span>
          <h2>Looking through<br /><em>the album…</em></h2>
          <p>Matching your smile, one memory at a time.</p>
          <div class="searching__dots" aria-hidden="true">
            <span></span><span></span><span></span>
          </div>
        </div>

        <p class="searching__note">
          <app-icon name="shield" [size]="13" />
          Your selfie is only in memory, never saved
        </p>
      </div>
    }
  `,
  styles: [
    `
      :host {
        display: contents;
      }

      .searching {
        position: fixed;
        inset: 0;
        z-index: 120;
        display: grid;
        place-items: center;
        overflow: hidden;
        padding: 30px;
        color: var(--ink);
        background:
          radial-gradient(800px 620px at 50% 30%, rgba(185, 138, 78, 0.16), transparent 62%),
          radial-gradient(700px 520px at 20% 90%, rgba(110, 29, 43, 0.1), transparent 58%),
          color-mix(in srgb, var(--bg) 95%, transparent);
        backdrop-filter: blur(22px) saturate(1.05);
        -webkit-backdrop-filter: blur(22px) saturate(1.05);
        animation: fade-in 0.25s ease both;
      }

      .searching__halo {
        position: absolute;
        top: 50%;
        left: 50%;
        width: min(62vw, 620px);
        aspect-ratio: 1;
        border: 1px solid color-mix(in srgb, var(--primary) 20%, transparent);
        border-radius: 50%;
        transform: translate(-50%, -50%);
        animation: breathe 4.2s var(--ease) infinite;
      }

      .searching__halo--two {
        width: min(46vw, 460px);
        border-color: color-mix(in srgb, var(--gold) 30%, transparent);
        animation-delay: 0.6s;
      }

      .searching__halo--three {
        width: min(30vw, 300px);
        border-color: color-mix(in srgb, var(--primary) 12%, transparent);
        animation-delay: 1.2s;
      }

      .searching__content {
        position: relative;
        z-index: 1;
        display: flex;
        flex-direction: column;
        align-items: center;
        max-width: 560px;
        text-align: center;
      }

      .searching__mark {
        display: grid;
        place-items: center;
        width: 74px;
        height: 74px;
        margin-bottom: 26px;
        border-radius: 50%;
        background: var(--primary);
        color: var(--on-primary);
        box-shadow: 0 18px 50px color-mix(in srgb, var(--primary) 34%, transparent);
        animation: pulse 1.9s ease-in-out infinite;
      }

      .searching__eyebrow {
        font-size: 0.66rem;
        font-weight: 700;
        letter-spacing: 0.26em;
        text-transform: uppercase;
        color: var(--gold);
      }

      .searching h2 {
        margin-top: 14px;
        font-size: clamp(2.8rem, 6vw, 4.6rem);
        line-height: 1;
      }

      .searching h2 em {
        color: var(--primary);
        font-weight: 400;
      }

      .searching p {
        max-width: 360px;
        margin-top: 16px;
        color: var(--ink-soft);
        font-size: 0.95rem;
      }

      .searching__dots {
        display: flex;
        gap: 7px;
        margin-top: 30px;
      }

      .searching__dots span {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--primary);
        opacity: 0.28;
        animation: dot 1.3s ease-in-out infinite;
      }

      .searching__dots span:nth-child(2) {
        animation-delay: 0.18s;
      }

      .searching__dots span:nth-child(3) {
        animation-delay: 0.36s;
      }

      .searching__note {
        position: absolute;
        bottom: calc(24px + env(safe-area-inset-bottom));
        display: flex;
        align-items: center;
        gap: 7px;
        color: var(--muted);
        font-size: 0.68rem;
        letter-spacing: 0.02em;
      }

      @keyframes breathe {
        0%,
        100% {
          transform: translate(-50%, -50%) scale(0.96);
          opacity: 0.55;
        }
        50% {
          transform: translate(-50%, -50%) scale(1.03);
          opacity: 0.95;
        }
      }

      @keyframes pulse {
        0%,
        100% {
          transform: scale(1);
        }
        50% {
          transform: scale(1.06);
        }
      }

      @keyframes dot {
        0%,
        100% {
          opacity: 0.22;
          transform: translateY(0);
        }
        50% {
          opacity: 1;
          transform: translateY(-3px);
        }
      }

      @media (max-width: 560px) {
        .searching__note {
          font-size: 0.62rem;
          text-align: center;
        }

        .searching__mark {
          width: 62px;
          height: 62px;
        }
      }
    `,
  ],
})
export class SearchingComponent {
  readonly visible = input(false);
}
