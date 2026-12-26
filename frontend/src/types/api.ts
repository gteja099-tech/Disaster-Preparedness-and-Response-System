export type Lang = 'en' | 'hi' | 'te';

export type Hazard =
  | 'flood'
  | 'cyclone'
  | 'earthquake'
  | 'fire'
  | 'landslide'
  | 'severe_storm';

export type LocationId = 'IN-AP-VSKP' | 'IN-TS-HYD' | 'IN-GENERAL';

export interface LocationInfo {
  id: LocationId;
  locationId?: LocationId;
  name: string;
  state: string;
  description?: string;
  officialAlertsUrl?: string;
  supportedHazards?: Hazard[];
}

export interface HouseholdDetails {
  adults: number;
  children: number;
  olderAdults: number;
  mobilitySupport: boolean;
  medicationReminder: boolean;
  pets: number;
}

export interface Contact {
  name: string;
  role: string;
  relationship?: string;
  phone: string;
  isPrimary: boolean;
}

export interface CreatePlanPayload {
  title: string;
  hazard: Hazard;
  locationId: LocationId;
  lang: Lang;
  household: HouseholdDetails;
  contacts: Contact[];
  meetingPoint: string;
  backupMeetingPoint: string;
  checkIn: string;
  channel: string;
}

export interface PlanInput {
  title?: string;
  hazard: Hazard;
  lang: Lang;
  locationId: LocationId;
  household: HouseholdDetails | number;
  contacts: Contact[];
  meetingPoint: string;
  backupMeetingPoint: string;
  checkIn: string;
  channel: string;
  [key: string]: unknown;
}

export interface Source {
  id: string;
  publisher: string;
  title: string;
  url: string;
  section: string;
  checkedOn: string;
  language: Lang;
}

export interface GuideSection {
  id: string;
  phase?: 'before' | 'during' | 'after' | 'evacuation' | 'first_aid' | 'general';
  title: string;
  body: string;
  sourceIds?: string[];
}

export interface GuideContent {
  title: string;
  hazard: Hazard;
  locationId: LocationId;
  lang: Lang;
  contentLang?: Lang;
  revision: string;
  reviewedOn: string;
  verifiedTranslation?: boolean;
  withdrawn?: boolean;
  summary: string;
  sections: GuideSection[];
  sources: Source[];
}

export interface HelplineEntry {
  id: string;
  name: string;
  number: string;
  description: string;
  locationId: LocationId;
  language: Lang;
  reviewedOn: string;
  revision: string;
}

export interface ChecklistItem {
  id: string;
  label: string;
  note: string;
  category: 'supply' | 'task';
  done: boolean;
  sourceIds: string[];
}

export interface Plan {
  id: string;
  title?: string;
  version: number;
  input: PlanInput;
  guide: GuideContent;
  checklist: ChecklistItem[];
  doneCount: number;
  totalCount: number;
  updatedAt?: string;
  createdAt?: string;
}

export interface AuthUser {
  id: string;
  name: string;
  email: string;
  role?: 'USER' | 'ADMIN';
}

export interface CsrfTokenResponse {
  token: string;
  headerName: string;
}

export interface ApiErrorBody {
  code: string;
  message: string;
  fieldErrors?: Record<string, string>;
  requestId?: string;
}

export interface OfficialAlert {
  id: string;
  title: string;
  hazard: Hazard;
  locationId: LocationId;
  severity: 'info' | 'watch' | 'warning' | 'emergency';
  issuedAt: string;
  expiresAt?: string;
  sourceName: string;
  sourceUrl: string;
  summary: string;
}

export interface HealthResponse {
  status: string;
  service?: string;
  version?: string;
}

/* Practice & Drills */
export type ScenarioKey = 'network' | 'contact' | 'place';

export type DrillCheckCode =
  | 'offline_unconfirmed'
  | 'offline_confirmed'
  | 'primary_missing'
  | 'backup_missing'
  | 'backup_recorded'
  | 'place_missing'
  | 'alternate_missing'
  | 'alternate_repeated'
  | 'alternate_recorded';

export interface DrillCheck {
  key: ScenarioKey;
  code: DrillCheckCode;
  recorded: boolean;
}

export interface DrillResult {
  scenarios: ScenarioKey[];
  checks: DrillCheck[];
  gaps: number;
  total: number;
}

export interface DrillRunResponse {
  id: string;
  planVersion: number;
  createdAt: string;
  scenarios: ScenarioKey[];
  checks: DrillCheck[];
  gaps: number;
  total: number;
}

export interface DrillCoachResponse {
  mode: 'template' | 'generated';
  contentLang: Lang;
  questions: Array<{ key: ScenarioKey; text: string }>;
}

/* Evidence & Supplies */
export interface KitScanCandidate {
  itemId: string;
  observation: string;
}

export interface KitScanResponse {
  status?: string;
  mode: 'vision' | 'VISION_UNAVAILABLE';
  candidates: KitScanCandidate[];
  notice: string;
}

export type ClaimVerdict =
  | 'supported'
  | 'contradicted'
  | 'unverified'
  | 'outdated'
  | 'insufficient';

export interface ClaimEvidence {
  sourceId: string;
  section: string;
  summary: string;
}

export interface ClaimCheckResponse {
  verdict: ClaimVerdict;
  explanation: string;
  evidence: ClaimEvidence[];
  sources: Source[];
  checkedAt: string;
  contentLang: Lang;
  notice: string;
}

export interface DocSimplifyPoint {
  text: string;
  page: number;
}

export interface DocSimplifyResponse {
  mode: 'generated' | 'extractive';
  contentLang: Lang;
  pageCount: number;
  points: DocSimplifyPoint[];
  uncertainPages: number[];
  notice: string;
}

/* Chat */
export type ChatResponseMode = 'generated' | 'extractive' | 'insufficient' | 'urgent';

export interface ChatRequest {
  question: string;
  hazard: Hazard;
  locationId: LocationId;
  lang: Lang;
  allowCloud: boolean;
}

export interface ChatResponse {
  answer: string;
  mode?: ChatResponseMode;
  contentLang: Lang;
  sources: Source[];
  notice?: string;
}

/* Inventory & Budget */
export interface InventoryItem {
  itemId: string;
  version: number;
  ownedUnits: number;
  neededUnits: number;
  unitPricePaise: number | null;
  priority: 1 | 2 | 3;
  expiryDate: string | null;
}

export interface InventoryListResponse {
  items: InventoryItem[];
}

export type BudgetReason =
  | 'covered'
  | 'missing_price'
  | 'funded'
  | 'partial'
  | 'over_budget';

export interface BudgetLine {
  itemId: string;
  shortfall: number;
  buyUnits: number;
  costPaise: number;
  unfundedUnits: number;
  reason: BudgetReason;
}

export interface BudgetResponse {
  budgetPaise: number;
  spentPaise: number;
  remainingPaise: number;
  lines: BudgetLine[];
  unconfiguredItemIds: string[];
}

export function getHouseholdTotal(household: HouseholdDetails | number): number {
  if (typeof household === 'number') return household;
  return Math.max(1, (household.adults || 0) + (household.children || 0) + (household.olderAdults || 0));
}

export function toHouseholdObject(household: HouseholdDetails | number): HouseholdDetails {
  if (typeof household === 'number') {
    return {
      adults: Math.max(1, household),
      children: 0,
      olderAdults: 0,
      mobilitySupport: false,
      medicationReminder: false,
      pets: 0,
    };
  }
  return household;
}
