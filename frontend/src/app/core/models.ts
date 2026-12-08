export type ScanPhase =
  | "idle"
  | "listing"
  | "scanning"
  | "done"
  | "failed"
  | "cancelled";

export interface ScanState {
  running: boolean;
  phase: ScanPhase;
  total: number;
  done: number;
  failed: number;
  message: string;
  error: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface PhotoStats {
  total: number;
  ready: number;
  pending: number;
  processing: number;
  failed: number;
  faces: number;
  cached: number;
}

export interface ServiceAccountInfo {
  configured: boolean;
  email: string | null;
  source: string | null;
  error: string | null;
  managed_by_env: boolean;
}

export interface FolderInfo {
  id: string;
  name: string;
  url: string;
}

export interface SetupInfo {
  complete: boolean;
  service_account: ServiceAccountInfo;
  folder: FolderInfo | null;
}

export interface AppStateData {
  app: string;
  version: string;
  setup: SetupInfo;
  photos: PhotoStats;
  scan: ScanState;
  last_scan: { at: string | null; done: number; failed: number };
  models: { ready: boolean; loading: boolean; error: string | null };
  thresholds: { match: number; maybe: number };
  backend_direct_downloads: boolean;
}

export interface StatusResponse {
  pin_set: boolean;
  app: string;
  version: string;
}

export interface LoginResponse {
  ok: boolean;
  created: boolean;
  pin_set: boolean;
  needs_setup: boolean;
}

export interface ScanStatusResponse {
  scan: ScanState;
  photos: PhotoStats;
}

export interface ResultPhoto {
  id: number;
  name: string;
  folder: string;
  width: number | null;
  height: number | null;
  score: number;
  thumb: string;
  preview: string;
}

export interface SearchResult {
  matches: ResultPhoto[];
  maybe: ResultPhoto[];
  counts: { matches: number; maybe: number };
  face: { box: number[]; faces_detected: number };
  indexed_photos: number;
  faces_indexed: number;
  scan: ScanState;
  thresholds: { match: number; maybe: number };
  incomplete: boolean;
}

export interface ZipResponse {
  ok: boolean;
  url: string;
  count: number;
  expires_in: number;
}

export interface FolderResponse {
  ok: boolean;
  folder: FolderInfo;
}

export interface ApiFailure {
  status: number;
  code: string;
  message: string;
  attemptsLeft?: number;
  retryAfter?: number;
}
