import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';
import {
  ApiFailure,
  AppStateData,
  FolderResponse,
  LoginResponse,
  ScanStatusResponse,
  SearchResult,
  StatusResponse,
  ZipResponse,
} from './models';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);

  status(): Observable<StatusResponse> {
    return this.http.get<StatusResponse>('/api/status');
  }

  login(pin: string): Observable<LoginResponse> {
    return this.http.post<LoginResponse>('/api/login', { pin });
  }

  logout(): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>('/api/logout', {});
  }

  appState(): Observable<AppStateData> {
    return this.http.get<AppStateData>('/api/app-state');
  }

  scanStatus(): Observable<ScanStatusResponse> {
    return this.http.get<ScanStatusResponse>('/api/scan/status');
  }

  connectFolder(url: string): Observable<FolderResponse> {
    return this.http.post<FolderResponse>('/api/setup/folder', { url });
  }

  uploadServiceAccount(file: File): Observable<{ ok: boolean; email: string }> {
    const body = new FormData();
    body.append('file', file, file.name || 'service-account.json');
    return this.http.post<{ ok: boolean; email: string }>(
      '/api/setup/service-account',
      body,
    );
  }

  deleteServiceAccount(): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>('/api/setup/service-account');
  }

  startScan(retryFailed = false): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(
      `/api/scan${retryFailed ? '?retry_failed=true' : ''}`,
      {},
    );
  }

  cancelScan(): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>('/api/scan/cancel', {});
  }

  search(selfie: File): Observable<SearchResult> {
    const body = new FormData();
    body.append('selfie', selfie, selfie.name || 'selfie.jpg');
    return this.http.post<SearchResult>('/api/search', body);
  }

  zip(ids: number[]): Observable<ZipResponse> {
    return this.http.post<ZipResponse>('/api/zip', { ids });
  }

  deleteFaceData(): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>('/api/delete-face-data', {});
  }

  photoDownloadUrl(id: number): string {
    return `/api/photos/${id}/download`;
  }
}

export function parseApiError(error: unknown): ApiFailure {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      status: 0,
      code: 'unknown',
      message: 'Something went wrong. Please try again.',
    };
  }

  let code = 'http_error';
  let message = '';
  let attemptsLeft: number | undefined;
  let retryAfter: number | undefined;
  const body = error.error as
    | { detail?: unknown }
    | string
    | null
    | undefined;

  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = body.detail;
    if (typeof detail === 'string') {
      message = detail;
    } else if (detail && typeof detail === 'object') {
      const record = detail as Record<string, unknown>;
      if (typeof record['code'] === 'string') code = record['code'];
      if (typeof record['message'] === 'string') message = record['message'];
      if (typeof record['attempts_left'] === 'number') {
        attemptsLeft = record['attempts_left'];
      }
      if (typeof record['retry_after'] === 'number') {
        retryAfter = record['retry_after'];
      }
    }
  } else if (typeof body === 'string' && body.trim()) {
    message = body;
  }

  if (!message) {
    if (error.status === 0) {
      message =
        'We could not reach the album. Check the connection and try again.';
    } else if (error.status === 401) {
      message = 'Your session has ended. Unlock the album again.';
    } else if (error.status === 403) {
      message = 'That request was not allowed.';
    } else if (error.status === 404) {
      message = 'We could not find that anymore.';
    } else if (error.status === 413) {
      message = 'That photo is too large. Try a smaller one.';
    } else if (error.status === 429) {
      message = 'Too many tries. Please wait a little before trying again.';
    } else if (error.status >= 500) {
      message = 'The album server had a problem. Please try again.';
    } else {
      message = 'Something went wrong. Please try again.';
    }
  }

  return {
    status: error.status,
    code,
    message,
    attemptsLeft,
    retryAfter,
  };
}
