import type {
  AuthUser,
  GuideContent,
  HelplineEntry,
  OfficialAlert,
  Plan,
} from '../types/api';

/**
 * STRICTLY SEPARATE SYNTHETIC TEST/PREVIEW FIXTURES.
 * Never used as silent production data when backend is available.
 * Only loaded when the user explicitly clicks "Load synthetic demo preview"
 * or inside automated unit tests.
 */
export const SYNTHETIC_DEMO_USER: AuthUser = {
  id: 'demo-user-a',
  name: 'Demo Household A (Synthetic)',
  email: 'demo-a@example.invalid',
};

export const SYNTHETIC_DEMO_USER_B: AuthUser = {
  id: 'demo-user-b',
  name: 'Demo Household B (Synthetic)',
  email: 'demo-b@example.invalid',
};

export const SYNTHETIC_GUIDE: GuideContent = {
  title: 'Flood Preparedness Guide (Synthetic Fixture)',
  hazard: 'flood',
  locationId: 'IN-AP-VSKP',
  lang: 'en',
  contentLang: 'en',
  revision: 'rev-fixture-1',
  reviewedOn: '2026-12-01',
  verifiedTranslation: true,
  summary:
    'Synthetic fixture for frontend verification when the Spring backend on :8080 is offline. Replace with live GET /api/v1/guides.',
  sections: [
    {
      id: 'before',
      title: 'Before heavy rain',
      body: 'Keep drinking water, torch, spare batteries, medicines, and important documents sealed in waterproof bags.',
      sourceIds: ['src-ndma-flood'],
    },
    {
      id: 'during',
      title: 'During waterlogging',
      body: 'Avoid walking or driving through moving water. Follow official district evacuation updates and local authorities.',
      sourceIds: ['src-ndma-flood'],
    },
  ],
  sources: [
    {
      id: 'src-ndma-flood',
      publisher: 'NDMA (Fixture Reference)',
      title: 'Flood Preparedness Checklist',
      url: 'https://ndma.gov.in/',
      section: 'Household Readiness',
      checkedOn: '2026-12-01',
      language: 'en',
    },
  ],
};

export const SYNTHETIC_HELPLINES: HelplineEntry[] = [
  {
    id: 'hl-112',
    name: 'National Emergency Number',
    number: '112',
    description: 'Emergency police, fire, and medical dispatch (India).',
    locationId: 'IN-GENERAL',
    language: 'en',
    reviewedOn: '2026-12-01',
    revision: 'rev-fixture-1',
  },
  {
    id: 'hl-1077',
    name: 'District Emergency Operations Centre',
    number: '1077',
    description: 'Toll-free district disaster control room helpline.',
    locationId: 'IN-AP-VSKP',
    language: 'en',
    reviewedOn: '2026-12-01',
    revision: 'rev-fixture-1',
  },
];

export const SYNTHETIC_ALERTS: OfficialAlert[] = [
  {
    id: 'alert-demo-1',
    title: 'Sample Fixture Notice (Not a Live Warning)',
    hazard: 'flood',
    locationId: 'IN-AP-VSKP',
    severity: 'info',
    issuedAt: '2026-12-23T06:00:00Z',
    sourceName: 'Fixture Adapter — Connect backend /api/v1/alerts',
    sourceUrl: 'https://mausam.imd.gov.in/',
    summary:
      'No live official alerts loaded because the backend service on port 8080 is not running. Always check official portals.',
  },
];

export function createSyntheticPlanA(): Plan {
  return {
    id: 'plan-demo-a-1',
    version: 1,
    input: {
      hazard: 'flood',
      lang: 'en',
      locationId: 'IN-AP-VSKP',
      household: 4,
      contacts: [
        { name: 'Rao', role: 'Primary contact', phone: '9800000001', isPrimary: true },
      ],
      meetingPoint: 'Community Hall Gate A',
      backupMeetingPoint: '',
      checkIn: 'Every 6 hours',
      channel: 'SMS',
    },
    guide: SYNTHETIC_GUIDE,
    checklist: [
      { id: 'sup-water', label: 'Drinking water (sealed)', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-torch', label: 'Torch / flashlight', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-batteries', label: 'Spare batteries', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-first-aid', label: 'First aid kit', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-meds', label: 'Essential medicines', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-docs', label: 'Copies of key IDs & documents', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-radio', label: 'Battery radio', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-food', label: 'Ready-to-eat dry food', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-whistle', label: 'Whistle', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-powerbank', label: 'Charged power bank', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-hygiene', label: 'Soap & hygiene supplies', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'sup-cash', label: 'Small cash reserve', note: '', category: 'supply', done: true, sourceIds: ['src-ndma-flood'] },
      { id: 'task-contacts', label: 'Review household emergency contacts', note: '', category: 'task', done: true, sourceIds: ['src-ndma-flood'] },
    ],
    doneCount: 13,
    totalCount: 13,
    updatedAt: '2026-12-23T05:30:00Z',
  };
}

export function createSyntheticPlanB(): Plan {
  return {
    id: 'plan-demo-b-1',
    version: 1,
    input: {
      hazard: 'cyclone',
      lang: 'te',
      locationId: 'IN-TS-HYD',
      household: 2,
      contacts: [
        { name: 'Kiran', role: 'Primary', phone: '9900000001', isPrimary: true },
        { name: 'Meera', role: 'Backup', phone: '9900000002', isPrimary: false },
      ],
      meetingPoint: 'East Library Entrance',
      backupMeetingPoint: 'Metro Gate 3',
      checkIn: '08:00 and 20:00',
      channel: 'Call',
    },
    guide: { ...SYNTHETIC_GUIDE, hazard: 'cyclone', locationId: 'IN-TS-HYD', lang: 'te' },
    checklist: [
      { id: 'sup-water', label: 'Drinking water (sealed)', note: '', category: 'supply', done: false, sourceIds: [] },
      { id: 'sup-torch', label: 'Torch / flashlight', note: '', category: 'supply', done: true, sourceIds: [] },
    ],
    doneCount: 1,
    totalCount: 2,
    updatedAt: '2026-12-23T06:10:00Z',
  };
}
