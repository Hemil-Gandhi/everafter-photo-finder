import { computed, Injectable, signal } from '@angular/core';
import { SearchResult } from './models';

const STORAGE_KEY = 'everafter:last-search';

@Injectable({ providedIn: 'root' })
export class ResultStore {
  readonly result = signal<SearchResult | null>(this.restore());
  readonly hasResults = computed(() => {
    const result = this.result();
    return (
      !!result && (result.matches.length > 0 || result.maybe.length > 0)
    );
  });
  readonly allPhotos = computed(() => {
    const result = this.result();
    if (!result) return [];
    return [...result.matches, ...result.maybe];
  });

  save(result: SearchResult): void {
    this.result.set(result);
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(result));
    } catch {
      // Storage is a convenience, never required.
    }
  }

  clear(): void {
    this.result.set(null);
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // Nothing to do.
    }
  }

  private restore(): SearchResult | null {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw) as Partial<SearchResult>;
      if (!Array.isArray(parsed.matches) || !Array.isArray(parsed.maybe)) {
        return null;
      }
      return parsed as SearchResult;
    } catch {
      return null;
    }
  }
}
