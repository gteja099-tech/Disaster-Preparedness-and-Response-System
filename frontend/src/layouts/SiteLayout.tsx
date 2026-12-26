import { Outlet } from 'react-router-dom';
import { AppShell } from '../components/layout/AppShell';

export function SiteLayout() {
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  );
}
