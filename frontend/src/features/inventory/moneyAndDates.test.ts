import { describe, expect, it } from 'vitest';
import {
  classifyExpiry,
  formatPaiseInput,
  formatPaiseToInr,
  getTodayKolkata,
  isValidIsoDate,
  parseInrToPaise,
} from './moneyAndDates';

describe('moneyAndDates exact INR & Asia/Kolkata expiry helpers', () => {
  it('distinguishes blank price (null) from explicit ₹0 (0)', () => {
    expect(parseInrToPaise('')).toEqual({ ok: true, paise: null });
    expect(parseInrToPaise('   ')).toEqual({ ok: true, paise: null });
    expect(parseInrToPaise('0')).toEqual({ ok: true, paise: 0 });
    expect(parseInrToPaise('0.00')).toEqual({ ok: true, paise: 0 });
  });

  it('converts valid INR amounts to exact integer paise without floating drift', () => {
    expect(parseInrToPaise('19.99')).toEqual({ ok: true, paise: 1999 });
    expect(parseInrToPaise('120')).toEqual({ ok: true, paise: 12000 });
    expect(parseInrToPaise('1,234.5')).toEqual({ ok: true, paise: 123450 });
    expect(formatPaiseInput(12000)).toBe('120');
    expect(formatPaiseInput(12050)).toBe('120.50');
    expect(formatPaiseInput(null)).toBe('');
    expect(formatPaiseToInr(0)).toContain('0.00');
    expect(formatPaiseToInr(null)).toBe('Unknown price');
  });

  it('rejects fractional paise, negative numbers, and invalid text', () => {
    expect(parseInrToPaise('12.345').ok).toBe(false);
    expect(parseInrToPaise('-1').ok).toBe(false);
    expect(parseInrToPaise('abc').ok).toBe(false);
  });

  it('classifies YYYY-MM-DD dates without timezone shift using Asia/Kolkata calendar day', () => {
    // 2026-12-23T20:00:00Z is already 2026-12-24 in Asia/Kolkata (+05:30)
    const lateUtc = new Date('2026-12-23T20:00:00Z');
    const kolkataToday = getTodayKolkata(lateUtc);
    expect(kolkataToday).toBe('2026-12-24');

    expect(classifyExpiry(null, kolkataToday)).toBe('missing');
    expect(classifyExpiry('2026-12-23', kolkataToday)).toBe('past');
    expect(classifyExpiry('2026-12-24', kolkataToday)).toBe('today');
    expect(classifyExpiry('2027-01-23', kolkataToday)).toBe('next30');
    expect(classifyExpiry('2027-01-24', kolkataToday)).toBe('later');
    expect(isValidIsoDate('2026-02-30')).toBe(false);
  });
});
