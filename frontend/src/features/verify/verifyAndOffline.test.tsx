import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ClaimChecker } from './ClaimChecker';
import {
  buildOfflineKey,
  loadOfflineIndex,
  saveOfflineBundle,
} from '../offline/offlineStore';
import { SYNTHETIC_GUIDE, SYNTHETIC_HELPLINES } from '../../fixtures/demoFixtures';

describe('ClaimChecker safety & offlineStore rules', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('escapes HTML, clears earlier results on draft change, and shows no verdict on error', async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/auth/csrf')) {
        return new Response(JSON.stringify({ token: 'tok', headerName: 'X-CSRF-TOKEN' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({
          verdict: 'unverified',
          explanation: '<img src=x onerror=alert(1)> Check official portal',
          evidence: [],
          sources: [],
          checkedAt: '2026-12-23T10:00:00Z',
          contentLang: 'en',
          notice: 'No all-clear inferred from absent evidence.',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    });

    render(
      <ClaimChecker
        defaultHazard="flood"
        defaultLocationId="IN-AP-VSKP"
        lang="en"
        onOpenAlerts={() => undefined}
      />
    );

    const textarea = screen.getByLabelText(/Forwarded claim text/i);
    await user.type(textarea, 'Evacuation rumour test');
    await user.click(screen.getByRole('button', { name: /^Check claim$/i }));

    await waitFor(() => expect(screen.getByTestId('claim-result')).toBeInTheDocument());
    expect(screen.getByTestId('claim-result').innerHTML).not.toContain('<img');
    expect(screen.getByTestId('claim-result')).toHaveTextContent(
      '<img src=x onerror=alert(1)>'
    );

    // Changing draft clears earlier verdict immediately
    await user.type(textarea, ' updated');
    expect(screen.queryByTestId('claim-result')).not.toBeInTheDocument();

    // Failed lookup never produces a false verdict
    fetchSpy.mockImplementation(async (input) => {
      if (String(input).endsWith('/auth/csrf')) {
        return new Response(JSON.stringify({ token: 'tok', headerName: 'X-CSRF-TOKEN' }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      return new Response(
        JSON.stringify({ code: 'PROVIDER_DOWN', message: 'Service unavailable' }),
        { status: 503, headers: { 'Content-Type': 'application/json' } }
      );
    });
    await user.click(screen.getByRole('button', { name: /^Check claim$/i }));
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(/no verdict generated/i)
    );
    expect(screen.queryByTestId('claim-result')).not.toBeInTheDocument();
  });

  it('keys offline guide bundles by lang/location/hazard/revision and purges withdrawn guides', () => {
    const key = buildOfflineKey('en', 'IN-AP-VSKP', 'flood', 'rev-fixture-1');
    const saved = saveOfflineBundle(SYNTHETIC_GUIDE, SYNTHETIC_HELPLINES);
    expect(saved).toHaveLength(1);
    expect(saved[0].key).toBe(key);

    // Saving a new revision replaces the old revision for the same scope
    const rev2 = saveOfflineBundle(
      { ...SYNTHETIC_GUIDE, revision: 'rev-fixture-2' },
      SYNTHETIC_HELPLINES
    );
    expect(rev2).toHaveLength(1);
    expect(rev2[0].revision).toBe('rev-fixture-2');

    // Withdrawal purges the scope from the local index
    saveOfflineBundle(
      { ...SYNTHETIC_GUIDE, revision: 'rev-fixture-3', withdrawn: true },
      SYNTHETIC_HELPLINES
    );
    expect(loadOfflineIndex()).toHaveLength(0);
  });
});
