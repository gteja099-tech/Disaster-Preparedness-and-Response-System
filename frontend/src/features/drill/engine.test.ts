import { describe, expect, it } from 'vitest';
import {
  buildRecallPrompts,
  canCompareRuns,
  canonicalizeScenarios,
  checkRecallAnswer,
  compareDrillResults,
  normalizeText,
  runDrill,
} from './engine';

describe('drill engine', () => {
  it('orders and deduplicates scenarios canonically', () => {
    expect(canonicalizeScenarios(['place', 'network', 'place', 'contact'])).toEqual([
      'network',
      'contact',
      'place',
    ]);
  });

  it('normalizes Unicode NFKC, whitespace, and case', () => {
    expect(normalizeText('  Ｃｏｍｍｕｎｉｔｙ   Hall  ')).toBe('community hall');
  });

  it('reproduces 3 -> 2 -> 0 repair flow for the 4-person demo household', () => {
    const startInput = {
      contacts: [{ name: 'Rao', role: 'Primary', phone: '9800000001', isPrimary: true }],
      meetingPoint: 'Community Hall Gate A',
      backupMeetingPoint: '',
    };

    const run1 = runDrill(startInput, ['network', 'contact', 'place'], false);
    expect(run1.gaps).toBe(3);
    expect(run1.total).toBe(3);
    expect(run1.checks.map((c) => c.code)).toEqual([
      'offline_unconfirmed',
      'backup_missing',
      'alternate_missing',
    ]);

    const partial = runDrill(startInput, ['network', 'contact', 'place'], true);
    expect(partial.gaps).toBe(2);

    const fixedInput = {
      contacts: [
        { name: 'Rao', role: 'Primary', phone: '9800000001', isPrimary: true },
        { name: 'Lakshmi', role: 'Backup', phone: '+91 98000-00002', isPrimary: false },
      ],
      meetingPoint: 'Community Hall Gate A',
      backupMeetingPoint: 'School Main Gate',
    };
    const run2 = runDrill(fixedInput, ['network', 'contact', 'place'], true);
    expect(run2.gaps).toBe(0);
    expect(run2.checks.every((c) => c.recorded)).toBe(true);

    const diff = compareDrillResults(run1, run2);
    expect(diff.every((row) => row.resolved)).toBe(true);
  });

  it('flags duplicate phone numbers and duplicate backup names as backup_missing', () => {
    const samePhone = runDrill(
      {
        contacts: [
          { name: 'Rao', role: 'Primary', phone: '98000-00001', isPrimary: true },
          { name: 'Lakshmi', role: 'Backup', phone: '+91 9800000001', isPrimary: false },
        ],
        meetingPoint: 'Gate A',
        backupMeetingPoint: 'Gate B',
      },
      ['contact'],
      false
    );
    expect(samePhone.checks[0].code).toBe('backup_missing');

    const sameName = runDrill(
      {
        contacts: [
          { name: 'Rao', role: 'Primary', phone: '9800000001', isPrimary: true },
          { name: ' rao ', role: 'Backup', phone: '9800000002', isPrimary: false },
        ],
        meetingPoint: 'Gate A',
        backupMeetingPoint: 'Gate B',
      },
      ['contact'],
      false
    );
    expect(sameName.checks[0].code).toBe('backup_missing');
  });

  it('flags multiple primaries or missing primary phone as primary_missing', () => {
    const multiplePrimary = runDrill(
      {
        contacts: [
          { name: 'A', role: 'Primary', phone: '9800000001', isPrimary: true },
          { name: 'B', role: 'Primary', phone: '9800000002', isPrimary: true },
        ],
        meetingPoint: 'Gate A',
        backupMeetingPoint: 'Gate B',
      },
      ['contact'],
      false
    );
    expect(multiplePrimary.checks[0].code).toBe('primary_missing');

    const noPhone = runDrill(
      {
        contacts: [{ name: 'A', role: 'Primary', phone: '', isPrimary: true }],
        meetingPoint: 'Gate A',
        backupMeetingPoint: 'Gate B',
      },
      ['contact'],
      false
    );
    expect(noPhone.checks[0].code).toBe('primary_missing');
  });

  it('detects missing and repeated meeting points using Unicode normalization', () => {
    const missingPrimary = runDrill(
      { contacts: [], meetingPoint: '  ', backupMeetingPoint: 'School' },
      ['place'],
      false
    );
    expect(missingPrimary.checks[0].code).toBe('place_missing');

    const repeated = runDrill(
      {
        contacts: [],
        meetingPoint: 'Park  Gate',
        backupMeetingPoint: 'Ｐａｒｋ gate',
      },
      ['place'],
      false
    );
    expect(repeated.checks[0].code).toBe('alternate_repeated');
  });

  it('does not leak raw phone numbers into drill results', () => {
    const secretPhone = '9876543210';
    const result = runDrill(
      {
        contacts: [{ name: 'Rao', role: 'Primary', phone: secretPhone, isPrimary: true }],
        meetingPoint: 'Gate A',
        backupMeetingPoint: '',
      },
      ['network', 'contact', 'place'],
      false
    );
    expect(JSON.stringify(result)).not.toContain(secretPhone);
  });

  it('builds recall prompts omitting blanks, duplicates, and phone numbers', () => {
    const prompts = buildRecallPrompts({
      contacts: [
        { name: 'Rao', role: 'Primary', phone: '9800000001', isPrimary: true },
      ],
      meetingPoint: 'Gate A',
      backupMeetingPoint: 'gate a',
      checkIn: 'Every 6 hours',
    });
    expect(prompts.map((p) => p.id)).toEqual(['primary_contact', 'check_in']);
    expect(JSON.stringify(prompts)).not.toContain('9800000001');
    expect(checkRecallAnswer(' rao ', prompts[0].expectedNormalized)).toBe(true);
    expect(checkRecallAnswer('Other', prompts[0].expectedNormalized)).toBe(false);
  });

  it('blocks comparing runs when account, plan, hazard, household, or scenarios differ', () => {
    const base = {
      accountId: 'acc-1',
      planId: 'plan-1',
      hazard: 'flood',
      household: 4,
      scenarios: ['network', 'contact', 'place'] as const,
    };
    const ctx = { ...base, scenarios: [...base.scenarios] };
    expect(canCompareRuns(ctx, { ...ctx })).toBe(true);
    expect(canCompareRuns(ctx, { ...ctx, accountId: 'acc-2' })).toBe(false);
    expect(canCompareRuns(ctx, { ...ctx, hazard: 'cyclone' })).toBe(false);
    expect(canCompareRuns(ctx, { ...ctx, scenarios: ['network'] })).toBe(false);
  });
});
