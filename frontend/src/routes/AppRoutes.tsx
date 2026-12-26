import { Navigate, Route, Routes } from 'react-router-dom';
import { SiteLayout } from '../layouts/SiteLayout';
import { AssistantPage } from '../pages/AssistantPage';
import { LoginPage, RegisterPage } from '../pages/AuthPages';
import { DashboardPage } from '../pages/DashboardPage';
import {
  FamilyActivityPage,
  FamilyCirclePage,
  LiveFamilyMapPage,
  SafetyCheckinPage,
  SosPage,
} from '../pages/FamilySafetyPages';
import {
  LiveDisasterMapPage,
  MyLocationPage,
  NearbyHelpPage,
  SavedLocationsPage,
} from '../pages/MonitoringPages';
import {
  AlertHistoryPage,
  LocationPrivacyPage,
  SmsPreferencesPage,
} from '../pages/NotificationsPages';
import { SimulationDemoPage } from '../pages/SimulationDemoPage';
import { ExerciseAlertPage, ExerciseJoinPage } from '../pages/ExercisePages';
import { AdminLayout } from '../pages/admin/AdminLayout';
import {
  AdminAuditPage,
  AdminCheckinsPage,
  AdminDashboardPage,
  AdminDiagnosticsPage,
  AdminLoginPage,
  AdminMapPage,
  AdminParticipantsPage,
  AdminPushHistoryPage,
  AdminSosPage,
  AdminSystemPage,
  CreateSimulationPage,
  SimulationsListPage,
} from '../pages/admin/AdminPages';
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
  ToolsHubPage,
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

        {/* Family Safety Network */}
        <Route path="/family" element={<FamilyCirclePage />} />
        <Route path="/family/map" element={<LiveFamilyMapPage />} />
        <Route path="/family/checkin" element={<SafetyCheckinPage />} />
        <Route path="/family/sos" element={<SosPage />} />
        <Route path="/family/activity" element={<FamilyActivityPage />} />

        {/* Disaster Monitoring */}
        <Route path="/monitoring/map" element={<LiveDisasterMapPage />} />
        <Route path="/monitoring/location" element={<MyLocationPage />} />
        <Route path="/monitoring/saved-locations" element={<SavedLocationsPage />} />
        <Route path="/monitoring/nearby" element={<NearbyHelpPage />} />

        {/* Notifications & Privacy */}
        <Route path="/notifications" element={<AlertHistoryPage />} />
        <Route path="/notifications/sms" element={<SmsPreferencesPage />} />
        <Route path="/notifications/privacy" element={<LocationPrivacyPage />} />

        {/* Isolated Evaluator Simulation Mode */}
        <Route path="/demo/simulation" element={<SimulationDemoPage />} />

        {/* Participant Controlled Exercise Enrollment & Alerts */}
        <Route path="/exercise/join" element={<ExerciseJoinPage />} />
        <Route path="/exercise/:id" element={<ExerciseAlertPage />} />

        {/* 5-6. Disaster Guides */}
        <Route path="/guides" element={<GuidesDirectoryPage />} />
        <Route path="/guides/:hazard" element={<GuideDetailPage />} />

        {/* 7-10, 24. Plans, Checklist, Contacts, History */}
        <Route path="/plan/new" element={<PlanWizardPage />} />
        <Route path="/plan" element={<PlanDetailsPage />} />
        <Route path="/plans/:id" element={<Navigate to="/plan" replace />} />
        <Route path="/plans/:id/checklist" element={<Navigate to="/checklist" replace />} />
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
        <Route path="/tools" element={<ToolsHubPage />} />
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

      {/* Dedicated Administrator Control Panel (separate sidebar shell & RBAC) */}
      <Route path="/admin/login" element={<AdminLoginPage />} />
      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Navigate to="/admin/dashboard" replace />} />
        <Route path="dashboard" element={<AdminDashboardPage />} />
        <Route path="simulations" element={<SimulationsListPage />} />
        <Route path="simulations/new" element={<CreateSimulationPage />} />
        <Route path="map" element={<AdminMapPage />} />
        <Route path="participants" element={<AdminParticipantsPage />} />
        <Route path="checkins" element={<AdminCheckinsPage />} />
        <Route path="sos" element={<AdminSosPage />} />
        <Route path="notifications" element={<AdminPushHistoryPage />} />
        <Route path="push-history" element={<AdminPushHistoryPage />} />
        <Route path="feeds" element={<AdminSystemPage view="feeds" />} />
        <Route path="health" element={<AdminSystemPage view="health" />} />
        <Route path="diagnostics" element={<AdminDiagnosticsPage />} />
        <Route path="audit" element={<AdminAuditPage />} />
        <Route path="settings" element={<AdminSystemPage view="settings" />} />
      </Route>
    </Routes>
  );
}
