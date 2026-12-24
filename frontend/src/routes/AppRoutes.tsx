import { Route, Routes } from 'react-router-dom';
import { SiteLayout } from '../layouts/SiteLayout';
import { AssistantPage } from '../pages/AssistantPage';
import { LoginPage, RegisterPage } from '../pages/AuthPages';
import { DashboardPage } from '../pages/DashboardPage';
import { GuideDetailPage, GuidesDirectoryPage } from '../pages/GuidesPages';
import {
  AlertsPage,
  ErrorPage,
  EvacuationPage,
  FirstAidPage,
  HelpSourcesPage,
  OfflineFallbackPage,
  SettingsPage,
} from '../pages/InfoPages';
import { LandingPage } from '../pages/LandingPage';
import {
  ChecklistPage,
  ContactsPage,
  HistoryPage,
  PlanDetailsPage,
} from '../pages/PlanPages';
import { PlanWizardPage } from '../pages/PlanWizardPage';
import {
  BudgetExpiryPage,
  DocumentSimplifierPage,
  KitScannerPage,
  MisinformationPage,
  OfflineResourcesPage,
  PracticePage,
  QrCardPage,
} from '../pages/PracticeAndToolsPages';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        {/* 1. Landing */}
        <Route path="/" element={<LandingPage />} />

        {/* 2-3. Auth */}
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        {/* 4. Dashboard */}
        <Route path="/dashboard" element={<DashboardPage />} />

        {/* 5-6. Disaster Guides */}
        <Route path="/guides" element={<GuidesDirectoryPage />} />
        <Route path="/guides/:hazard" element={<GuideDetailPage />} />

        {/* 7-10, 24. Plans, Checklist, Contacts, History */}
        <Route path="/plan/new" element={<PlanWizardPage />} />
        <Route path="/plan" element={<PlanDetailsPage />} />
        <Route path="/checklist" element={<ChecklistPage />} />
        <Route path="/contacts" element={<ContactsPage />} />
        <Route path="/history" element={<HistoryPage />} />

        {/* 11. AI Assistant */}
        <Route path="/assistant" element={<AssistantPage />} />

        {/* 12-14. Alerts, First Aid, Evacuation */}
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/first-aid" element={<FirstAidPage />} />
        <Route path="/evacuation" element={<EvacuationPage />} />

        {/* 15-17. Practice (Simulation, Stress Test, Memory Challenge) */}
        <Route path="/practice" element={<PracticePage mode="hub" />} />
        <Route path="/practice/simulation" element={<PracticePage mode="simulation" />} />
        <Route path="/practice/stress-test" element={<PracticePage mode="stress-test" />} />
        <Route path="/practice/memory" element={<PracticePage mode="memory" />} />

        {/* 18-23. Tools */}
        <Route path="/tools/kit-scanner" element={<KitScannerPage />} />
        <Route path="/tools/misinformation" element={<MisinformationPage />} />
        <Route path="/tools/document-simplifier" element={<DocumentSimplifierPage />} />
        <Route path="/tools/qr-card" element={<QrCardPage />} />
        <Route path="/tools/budget" element={<BudgetExpiryPage focus="budget" />} />
        <Route path="/tools/expiry" element={<BudgetExpiryPage focus="expiry" />} />

        {/* 25-27. Offline, Settings, Help */}
        <Route path="/offline" element={<OfflineResourcesPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/help" element={<HelpSourcesPage />} />

        {/* 28. Offline & Error Fallbacks */}
        <Route path="/offline-fallback" element={<OfflineFallbackPage />} />
        <Route path="*" element={<ErrorPage />} />
      </Route>
    </Routes>
  );
}
