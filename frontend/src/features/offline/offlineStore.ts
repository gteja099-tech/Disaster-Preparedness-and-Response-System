import type { GuideContent, Hazard, HelplineEntry, Lang, LocationId } from '../../types/api';

export const OFFLINE_INDEX_KEY = 'saathi.offline.publicGuideIndex.v1';
export const OFFLINE_PAYLOAD_PREFIX = 'saathi.offline.publicPayload.v1.';

export interface OfflineIndexEntry {
  key: string;
  lang: Lang;
  locationId: LocationId;
  hazard: Hazard;
  revision: string;
  reviewedOn: string;
  savedAt: string;
  title: string;
  withdrawn?: boolean;
}

export interface OfflineBundlePayload {
  guide: GuideContent;
  helplines: HelplineEntry[];
}

export function buildOfflineKey(
  lang: Lang,
  locationId: LocationId,
  hazard: Hazard,
  revision: string
): string {
  return `${lang}|${locationId}|${hazard}|${revision}`;
}

export function loadOfflineIndex(): OfflineIndexEntry[] {
  try {
    const raw = localStorage.getItem(OFFLINE_INDEX_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (item): item is OfflineIndexEntry =>
        typeof item === 'object' &&
        item !== null &&
        typeof (item as OfflineIndexEntry).key === 'string' &&
        !(item as OfflineIndexEntry).withdrawn
    );
  } catch {
    return [];
  }
}

function saveOfflineIndex(entries: OfflineIndexEntry[]): void {
  localStorage.setItem(OFFLINE_INDEX_KEY, JSON.stringify(entries));
}

function postToSw(message: Record<string, unknown>): void {
  if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
    navigator.serviceWorker.ready
      .then((reg) => {
        reg.active?.postMessage(message);
      })
      .catch(() => undefined);
  }
}

export function saveOfflineBundle(
  guide: GuideContent,
  helplines: HelplineEntry[]
): OfflineIndexEntry[] {
  if (guide.withdrawn) {
    return removeOfflineByScope(guide.lang, guide.locationId, guide.hazard);
  }

  const key = buildOfflineKey(guide.lang, guide.locationId, guide.hazard, guide.revision);
  const existing = loadOfflineIndex();

  // Purge older revisions for the exact same (lang, locationId, hazard)
  const filtered = existing.filter(
    (e) =>
      !(
        e.lang === guide.lang &&
        e.locationId === guide.locationId &&
        e.hazard === guide.hazard
      )
  );
  for (const old of existing) {
    if (
      old.lang === guide.lang &&
      old.locationId === guide.locationId &&
      old.hazard === guide.hazard &&
      old.key !== key
    ) {
      localStorage.removeItem(`${OFFLINE_PAYLOAD_PREFIX}${old.key}`);
      postToSw({ type: 'SAATHI_DELETE_PUBLIC_ENTRY', key: old.key });
    }
  }

  const entry: OfflineIndexEntry = {
    key,
    lang: guide.lang,
    locationId: guide.locationId,
    hazard: guide.hazard,
    revision: guide.revision,
    reviewedOn: guide.reviewedOn,
    savedAt: new Date().toISOString(),
    title: guide.title,
    withdrawn: Boolean(guide.withdrawn),
  };

  const payload: OfflineBundlePayload = { guide, helplines };
  localStorage.setItem(`${OFFLINE_PAYLOAD_PREFIX}${key}`, JSON.stringify(payload));
  postToSw({ type: 'SAATHI_CACHE_PUBLIC_ENTRY', key, payload });

  const next = [entry, ...filtered];
  saveOfflineIndex(next);
  postToSw({ type: 'SAATHI_PURGE_OBSOLETE', keepKeys: next.map((e) => e.key) });
  return next;
}

export function removeOfflineEntry(key: string): OfflineIndexEntry[] {
  const next = loadOfflineIndex().filter((e) => e.key !== key);
  localStorage.removeItem(`${OFFLINE_PAYLOAD_PREFIX}${key}`);
  saveOfflineIndex(next);
  postToSw({ type: 'SAATHI_DELETE_PUBLIC_ENTRY', key });
  return next;
}

export function removeOfflineByScope(
  lang: Lang,
  locationId: LocationId,
  hazard: Hazard
): OfflineIndexEntry[] {
  const current = loadOfflineIndex();
  const next = current.filter((e) => {
    const match = e.lang === lang && e.locationId === locationId && e.hazard === hazard;
    if (match) {
      localStorage.removeItem(`${OFFLINE_PAYLOAD_PREFIX}${e.key}`);
      postToSw({ type: 'SAATHI_DELETE_PUBLIC_ENTRY', key: e.key });
    }
    return !match;
  });
  saveOfflineIndex(next);
  return next;
}

export function readOfflinePayload(key: string): OfflineBundlePayload | null {
  try {
    const raw = localStorage.getItem(`${OFFLINE_PAYLOAD_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as OfflineBundlePayload;
    if (parsed.guide?.withdrawn) {
      removeOfflineEntry(key);
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}
