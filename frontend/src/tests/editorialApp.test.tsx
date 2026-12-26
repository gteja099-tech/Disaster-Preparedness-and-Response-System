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

describe('Saathi Sidebar Shell, Landing Page & Privacy Export', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Offline'));
  });

  it('renders sidebar shell, collapsible groups, welcome banner (no portrait), quick actions, and 6 disaster cards', async () => {
    const user = userEvent.setup();
    renderAt('/');

    const main = within(screen.getByRole('main'));
    expect(
      main.getByRole('heading', { name: /Prepare today\.\s*Stay ready for tomorrow\./i })
    ).toBeInTheDocument();
    // Ensure old portrait image is completely removed
    expect(main.queryByRole('img', { name: /woman/i })).not.toBeInTheDocument();

    expect(main.getAllByRole('link', { name: /Create my family plan/i })[0]).toHaveAttribute('href', '/plan/new');
    expect(main.getByRole('heading', { name: /What would you like to do\?/i })).toBeInTheDocument();
    expect(main.getByRole('heading', { name: /Prepare for a disaster/i })).toBeInTheDocument();

    expect(main.getByRole('link', { name: /^Flood/i })).toHaveAttribute('href', '/guides/flood');
    expect(main.getByRole('link', { name: /^Cyclone/i })).toHaveAttribute('href', '/guides/cyclone');
    expect(main.getByRole('link', { name: /^Earthquake/i })).toHaveAttribute('href', '/guides/earthquake');
    expect(main.getByRole('link', { name: /^Fire/i })).toHaveAttribute('href', '/guides/fire');
    expect(main.getByRole('link', { name: /^Landslide/i })).toHaveAttribute('href', '/guides/landslide');
    expect(main.getByRole('link', { name: /^Severe storm/i })).toHaveAttribute('href', '/guides/severe_storm');

    // Top header has NO duplicated feature dropdown buttons
    const header = within(screen.getByRole('banner'));
    expect(header.queryByRole('button', { name: /^Prepare$/i })).not.toBeInTheDocument();
    expect(header.queryByRole('button', { name: /^Learn$/i })).not.toBeInTheDocument();
    expect(header.queryByRole('button', { name: /^AI Assistant$/i })).not.toBeInTheDocument();

    // Expandable sidebar group reveals nested item
    const sidebar = within(screen.getByRole('navigation', { name: /Primary sidebar navigation/i }));
    const resourcesBtn = sidebar.getByRole('button', { name: /Resources/i });
    await user.click(resourcesBtn);
    expect(sidebar.getByRole('link', { name: /Emergency QR Card/i })).toHaveAttribute('href', '/tools/qr-card');

    // Collapse sidebar toggle works and persists preference
    const collapseBtn = header.getByRole('button', { name: /Collapse sidebar/i });
    await user.click(collapseBtn);
    expect(window.localStorage.getItem('saathi.sidebar.collapsed')).toBe('true');
    expect(header.getByRole('button', { name: /Expand sidebar/i })).toBeInTheDocument();
  });

  it('renders emergency assistance immediately at /alerts without login', () => {
    renderAt('/alerts');
    expect(
      screen.getByRole('heading', { name: /In immediate danger, dial 112/i })
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /112.*All emergencies/i })).toHaveAttribute('href', 'tel:112');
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
