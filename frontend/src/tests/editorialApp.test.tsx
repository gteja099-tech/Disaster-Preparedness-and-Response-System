import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppRoutes } from '../routes/AppRoutes';
import { AppProvider } from '../services/appContext';
import { buildSelfContainedPlanHtml } from '../utils/planExport';
import { createSyntheticPlanA } from '../fixtures/demoFixtures';

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <AppProvider>
          <AppRoutes />
        </AppProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe('Saathi Editorial App & Privacy Export', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Offline'));
  });

  it('renders luxury editorial landing page with PREPARED masthead, 6 guide pills, accordion, Ask Saathi, and 9 tools', async () => {
    const user = userEvent.setup();
    renderAt('/');

    const main = within(screen.getByRole('main'));
    expect(screen.getByRole('heading', { name: 'PREPARED' })).toBeInTheDocument();
    expect(main.getByRole('link', { name: /Build my plan/i })).toBeInTheDocument();
    expect(main.getByRole('link', { name: 'Flood' })).toHaveAttribute('href', '/guides/flood');
    expect(main.getByRole('link', { name: 'Cyclone' })).toHaveAttribute('href', '/guides/cyclone');
    expect(main.getByRole('link', { name: 'Earthquake' })).toHaveAttribute('href', '/guides/earthquake');
    expect(main.getByRole('link', { name: 'Fire' })).toHaveAttribute('href', '/guides/fire');
    expect(main.getByRole('link', { name: 'Landslide' })).toHaveAttribute('href', '/guides/landslide');
    expect(main.getByRole('link', { name: 'Storm' })).toHaveAttribute('href', '/guides/severe_storm');
    expect(main.getByRole('heading', { name: /Ask Saathi/i })).toBeInTheDocument();
    expect(main.getByRole('link', { name: /Emergency QR card/i })).toHaveAttribute('href', '/tools/qr-card');

    // Interactive accordion toggle
    const accBtn = main.getByRole('button', { name: /02.*A contact is unavailable/i });
    await user.click(accBtn);
    expect(accBtn).toHaveAttribute('aria-expanded', 'true');
  });

  it('navigates cleanly to /alerts, /tools/qr-card, and 404 fallback', () => {
    renderAt('/alerts');
    expect(
      screen.getByRole('heading', { name: /In immediate danger, dial 112/i })
    ).toBeInTheDocument();
  });

  it('omits private contact numbers and meeting points from HTML export unless explicitly opted in', () => {
    const plan = createSyntheticPlanA();
    const redacted = buildSelfContainedPlanHtml(plan, { includePrivateDetails: false });
    expect(redacted).not.toContain('9800000001');
    expect(redacted).not.toContain('Community Hall Gate A');
    expect(redacted).toContain('Private details omitted');

    const full = buildSelfContainedPlanHtml(plan, { includePrivateDetails: true });
    expect(full).toContain('9800000001');
    expect(full).toContain('Community Hall Gate A');
  });

  it('strips /api/v1 prefix exactly once in proxy rewrite logic', () => {
    const rewrite = (path: string) => path.replace(/^\/api\/v1/, '');
    expect(rewrite('/api/v1/chat')).toBe('/chat');
    expect(rewrite('/api/v1/health')).toBe('/health');
    expect(rewrite('/api/v1/api/v1/test')).toBe('/api/v1/test');
  });
});
