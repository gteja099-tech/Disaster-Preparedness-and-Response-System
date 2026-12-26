import {
  getHouseholdTotal,
  type Contact,
  type DrillCheck,
  type DrillCheckCode,
  type DrillResult,
  type HouseholdDetails,
  type PlanInput,
  type ScenarioKey,
} from '../../types/api';

export const CANONICAL_SCENARIOS: readonly ScenarioKey[] = [
  'network',
  'contact',
  'place',
] as const;

export const RECORDED_CODES: ReadonlySet<DrillCheckCode> = new Set<DrillCheckCode>([
  'offline_confirmed',
  'backup_recorded',
  'alternate_recorded',
]);

/**
 * Normalizes human-entered labels using Unicode NFKC normalization,
 * trimming, collapsing internal whitespace, and case folding.
 */
export function normalizeText(value: unknown): string {
  if (typeof value !== 'string') return '';
  return value.normalize('NFKC').trim().replace(/\s+/g, ' ').toLowerCase();
}

/**
 * Strips punctuation and whitespace from a phone number for duplicate comparison only.
 * Never returned in drill results or UI summaries.
 */
export function normalizePhone(value: unknown): string {
  if (typeof value !== 'string') return '';
  const digits = value.normalize('NFKC').replace(/\D+/g, '');
  if (digits.length === 12 && digits.startsWith('91')) {
    return digits.slice(2);
  }
  if (digits.length === 11 && digits.startsWith('0')) {
    return digits.slice(1);
  }
  return digits;
}

/** Returns selected scenarios deduplicated and sorted in canonical order. */
export function canonicalizeScenarios(selected: readonly ScenarioKey[]): ScenarioKey[] {
  const chosen = new Set<ScenarioKey>();
  for (const key of selected) {
    if (CANONICAL_SCENARIOS.includes(key)) {
      chosen.add(key);
    }
  }
  return CANONICAL_SCENARIOS.filter((key) => chosen.has(key));
}

function evaluateNetwork(offlineAgreed: boolean): DrillCheck {
  const code: DrillCheckCode = offlineAgreed
    ? 'offline_confirmed'
    : 'offline_unconfirmed';
  return {
    key: 'network',
    code,
    recorded: RECORDED_CODES.has(code),
  };
}

function evaluateContact(contacts: readonly Contact[]): DrillCheck {
  const safeContacts = Array.isArray(contacts) ? contacts : [];
  const primaryNamed = safeContacts.filter(
    (c) => c.isPrimary && normalizeText(c.name).length > 0
  );

  // Require a single named primary contact with a non-empty normalized phone.
  if (primaryNamed.length !== 1) {
    return { key: 'contact', code: 'primary_missing', recorded: false };
  }

  const primary = primaryNamed[0];
  const primaryName = normalizeText(primary.name);
  const primaryPhone = normalizePhone(primary.phone);

  if (!primaryPhone) {
    return { key: 'contact', code: 'primary_missing', recorded: false };
  }

  const hasValidBackup = safeContacts.some((candidate) => {
    if (candidate === primary || candidate.isPrimary) return false;
    const candName = normalizeText(candidate.name);
    const candPhone = normalizePhone(candidate.phone);
    if (!candName || !candPhone) return false;
    return candName !== primaryName && candPhone !== primaryPhone;
  });

  const code: DrillCheckCode = hasValidBackup ? 'backup_recorded' : 'backup_missing';
  return {
    key: 'contact',
    code,
    recorded: RECORDED_CODES.has(code),
  };
}

function evaluatePlace(meetingPoint: string, backupMeetingPoint: string): DrillCheck {
  const primary = normalizeText(meetingPoint);
  const backup = normalizeText(backupMeetingPoint);

  if (!primary) {
    return { key: 'place', code: 'place_missing', recorded: false };
  }
  if (!backup) {
    return { key: 'place', code: 'alternate_missing', recorded: false };
  }
  if (backup === primary) {
    return { key: 'place', code: 'alternate_repeated', recorded: false };
  }
  return { key: 'place', code: 'alternate_recorded', recorded: true };
}

/**
 * Pure deterministic household stress-test evaluator.
 * - Never mutates input.
 * - Never includes raw phone numbers in output.
 * - Never treats channel="other" as proof of an offline method.
 * - Counts only selected scenarios.
 */
export function runDrill(
  input: Pick<PlanInput, 'contacts' | 'meetingPoint' | 'backupMeetingPoint'>,
  selectedScenarios: readonly ScenarioKey[],
  offlineAgreed: boolean
): DrillResult {
  const scenarios = canonicalizeScenarios(selectedScenarios);
  const checks: DrillCheck[] = scenarios.map((key) => {
    switch (key) {
      case 'network':
        return evaluateNetwork(Boolean(offlineAgreed));
      case 'contact':
        return evaluateContact(input.contacts);
      case 'place':
        return evaluatePlace(input.meetingPoint, input.backupMeetingPoint);
    }
  });

  const gaps = checks.filter((c) => !c.recorded).length;
  return {
    scenarios,
    checks,
    gaps,
    total: checks.length,
  };
}

export interface RecallPrompt {
  id: 'primary_contact' | 'alternate_place' | 'check_in';
  labelKey: 'primary_contact' | 'alternate_place' | 'check_in';
  expectedDisplay: string;
  expectedNormalized: string;
}

/**
 * Builds recall challenge prompts from the live PlanInput.
 * - Omits blank fields.
 * - Omits duplicate alternate meeting points.
 * - Never asks for phone numbers.
 */
export function buildRecallPrompts(
  input: Pick<PlanInput, 'contacts' | 'meetingPoint' | 'backupMeetingPoint' | 'checkIn'>
): RecallPrompt[] {
  const prompts: RecallPrompt[] = [];

  const primary = Array.isArray(input.contacts)
    ? input.contacts.find((c) => c.isPrimary && normalizeText(c.name).length > 0)
    : undefined;
  if (primary) {
    prompts.push({
      id: 'primary_contact',
      labelKey: 'primary_contact',
      expectedDisplay: primary.name.trim(),
      expectedNormalized: normalizeText(primary.name),
    });
  }

  const primaryPlace = normalizeText(input.meetingPoint);
  const backupPlaceRaw = (input.backupMeetingPoint || '').trim();
  const backupPlaceNorm = normalizeText(backupPlaceRaw);
  if (backupPlaceNorm && backupPlaceNorm !== primaryPlace) {
    prompts.push({
      id: 'alternate_place',
      labelKey: 'alternate_place',
      expectedDisplay: backupPlaceRaw,
      expectedNormalized: backupPlaceNorm,
    });
  }

  const checkInRaw = (input.checkIn || '').trim();
  const checkInNorm = normalizeText(checkInRaw);
  if (checkInNorm) {
    prompts.push({
      id: 'check_in',
      labelKey: 'check_in',
      expectedDisplay: checkInRaw,
      expectedNormalized: checkInNorm,
    });
  }

  return prompts;
}

export function checkRecallAnswer(typedAnswer: string, expectedNormalized: string): boolean {
  const norm = normalizeText(typedAnswer);
  if (!norm || !expectedNormalized) return false;
  return norm === expectedNormalized;
}

export interface PracticeContextKey {
  accountId: string;
  planId: string;
  hazard: string;
  household: number;
  scenarios: ScenarioKey[];
}

export function normalizeHouseholdCount(household: HouseholdDetails | number): number {
  return getHouseholdTotal(household);
}

export function canCompareRuns(
  baseline: PracticeContextKey | null,
  replay: PracticeContextKey | null
): boolean {
  if (!baseline || !replay) return false;
  if (baseline.accountId !== replay.accountId) return false;
  if (baseline.planId !== replay.planId) return false;
  if (baseline.hazard !== replay.hazard) return false;
  if (baseline.household !== replay.household) return false;
  if (baseline.scenarios.length !== replay.scenarios.length) return false;
  return baseline.scenarios.every((s, idx) => s === replay.scenarios[idx]);
}

export interface DrillComparisonRow {
  key: ScenarioKey;
  baselineCode: DrillCheckCode;
  replayCode: DrillCheckCode;
  changed: boolean;
  resolved: boolean;
}

export function compareDrillResults(
  baseline: DrillResult,
  replay: DrillResult
): DrillComparisonRow[] {
  const replayByKey = new Map(replay.checks.map((c) => [c.key, c]));
  return baseline.checks
    .map((b) => {
      const r = replayByKey.get(b.key);
      if (!r) return null;
      return {
        key: b.key,
        baselineCode: b.code,
        replayCode: r.code,
        changed: b.code !== r.code,
        resolved: !b.recorded && r.recorded,
      };
    })
    .filter((row): row is DrillComparisonRow => row !== null);
}
