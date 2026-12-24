export const MAX_UNIT_PRICE_PAISE = 100_000_000;
export const MAX_BUDGET_PAISE = 1_000_000_000;

export type PaiseParseResult =
  | { ok: true; paise: number | null }
  | { ok: false; error: string };

/**
 * Parses an INR string into integer paise using exact decimal string math.
 * - Blank string -> null (distinct from explicit 0!)
 * - Rejects fractional paise (more than 2 decimal digits)
 * - Rejects negative or non-numeric strings
 */
export function parseInrToPaise(
  raw: string,
  options: { allowBlank?: boolean; maxPaise?: number } = {}
): PaiseParseResult {
  const allowBlank = options.allowBlank ?? true;
  const maxPaise = options.maxPaise ?? MAX_UNIT_PRICE_PAISE;
  const trimmed = raw.trim().replace(/,/g, '');

  if (trimmed === '') {
    if (allowBlank) return { ok: true, paise: null };
    return { ok: false, error: 'Enter a valid INR amount (0 or higher).' };
  }

  if (trimmed.startsWith('-')) {
    return { ok: false, error: 'Amount cannot be negative.' };
  }

  const match = /^(\d+)(?:\.(\d*))?$/.exec(trimmed);
  if (!match) {
    return { ok: false, error: 'Enter a valid INR number (e.g. 0, 90, or 120.50).' };
  }

  const rupeesPart = match[1];
  const fracPart = match[2] ?? '';

  if (fracPart.length > 2) {
    return {
      ok: false,
      error: 'Fractional paise are not allowed. Use at most 2 decimal places.',
    };
  }

  const paddedFrac = fracPart.padEnd(2, '0');
  const totalPaise = Number(rupeesPart) * 100 + Number(paddedFrac);

  if (!Number.isSafeInteger(totalPaise) || totalPaise < 0) {
    return { ok: false, error: 'Amount is out of supported range.' };
  }
  if (totalPaise > maxPaise) {
    return {
      ok: false,
      error: `Amount exceeds maximum allowed (${formatPaiseToInr(maxPaise)}).`,
    };
  }
  return { ok: true, paise: totalPaise };
}

export function formatPaiseInput(paise: number | null): string {
  if (paise === null) return '';
  const rupees = Math.floor(paise / 100);
  const rem = Math.abs(paise % 100);
  return rem === 0 ? String(rupees) : `${rupees}.${String(rem).padStart(2, '0')}`;
}

const INR_FORMATTER = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatPaiseToInr(paise: number | null): string {
  if (paise === null) return 'Unknown price';
  return INR_FORMATTER.format(paise / 100);
}

export function isValidIsoDate(ymd: string): boolean {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(ymd);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const d = new Date(Date.UTC(year, month - 1, day));
  return (
    d.getUTCFullYear() === year &&
    d.getUTCMonth() === month - 1 &&
    d.getUTCDate() === day
  );
}

/**
 * Returns today's calendar date (YYYY-MM-DD) in Asia/Kolkata without UTC shift.
 */
export function getTodayKolkata(now: Date = new Date()): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(now);

  const year = parts.find((p) => p.type === 'year')?.value ?? '1970';
  const month = parts.find((p) => p.type === 'month')?.value ?? '01';
  const day = parts.find((p) => p.type === 'day')?.value ?? '01';
  return `${year}-${month}-${day}`;
}

function ymdToUtcDayNumber(ymd: string): number {
  const [y, m, d] = ymd.split('-').map(Number);
  return Math.floor(Date.UTC(y, m - 1, d) / 86_400_000);
}

export type ExpiryBucket = 'missing' | 'past' | 'today' | 'next30' | 'later';

export function classifyExpiry(
  expiryDate: string | null,
  todayYmd: string = getTodayKolkata()
): ExpiryBucket {
  if (!expiryDate || !isValidIsoDate(expiryDate)) return 'missing';
  const diffDays = ymdToUtcDayNumber(expiryDate) - ymdToUtcDayNumber(todayYmd);
  if (diffDays < 0) return 'past';
  if (diffDays === 0) return 'today';
  if (diffDays <= 30) return 'next30';
  return 'later';
}
