import { Globe, MapPin, Menu, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import type { AuthUser, Lang, LocationId } from '../../types/api';
import { LOCATION_LIST } from '../../utils/disasterMeta';
import { EmergencyButton } from './EmergencyButton';
import { ProfileDropdown } from './ProfileDropdown';

export function TopHeader({
  title,
  breadcrumb,
  sidebarCollapsed,
  lang,
  locationId,
  user,
  onToggleSidebar,
  onOpenMobileDrawer,
  onChangeLang,
  onChangeLocation,
  onSignOut,
}: {
  title: string;
  breadcrumb?: string;
  sidebarCollapsed: boolean;
  lang: Lang;
  locationId: LocationId;
  user: AuthUser | null;
  onToggleSidebar: () => void;
  onOpenMobileDrawer: () => void;
  onChangeLang: (lang: Lang) => void;
  onChangeLocation: (loc: LocationId) => void;
  onSignOut: () => void;
}) {
  return (
    <header className="sticky top-0 z-40 h-[70px] bg-white/95 backdrop-blur-md border-b border-[#E3E7E1] px-3 sm:px-5 lg:px-7 flex items-center justify-between gap-3">
      {/* Left: Toggle + Page Title + optional breadcrumb */}
      <div className="flex items-center gap-2.5 sm:gap-3.5 min-w-0">
        {/* Mobile drawer toggle */}
        <button
          type="button"
          onClick={onOpenMobileDrawer}
          aria-label="Open navigation menu"
          className="md:hidden w-10 h-10 rounded-xl border border-[#DCE2DC] bg-[#F8F8F6] hover:bg-[#E6F2ED] text-[#0C302A] inline-flex items-center justify-center shrink-0 cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A]"
        >
          <Menu size={19} aria-hidden="true" />
        </button>

        {/* Tablet/Desktop sidebar collapse toggle */}
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-expanded={!sidebarCollapsed}
          title={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="hidden md:inline-flex w-9 h-9 rounded-xl border border-[#DCE2DC] bg-[#F8F8F6] hover:bg-[#E6F2ED] hover:border-[#B8D8CA] text-[#415550] hover:text-[#0E4F4A] items-center justify-center shrink-0 cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0E4F4A]"
        >
          {sidebarCollapsed ? (
            <PanelLeftOpen size={17} aria-hidden="true" />
          ) : (
            <PanelLeftClose size={17} aria-hidden="true" />
          )}
        </button>

        <div className="min-w-0">
          {breadcrumb && (
            <p className="hidden sm:block text-[12px] font-medium text-[#667873] leading-none mb-0.5 truncate">
              {breadcrumb}
            </p>
          )}
          <p className="font-display font-bold text-[16.5px] sm:text-[18px] leading-tight text-[#0C302A] truncate">
            {title}
          </p>
        </div>
      </div>

      {/* Right: Location, Language, Emergency Help, Profile */}
      <div className="flex items-center gap-2 shrink-0">
        {/* Location selector (desktop + wide tablet) */}
        <div className="hidden xl:inline-flex items-center gap-1.5 border border-[#C9D0C8] bg-[#F8F8F6] rounded-full pl-3 pr-2 h-[38px]">
          <MapPin size={14} className="text-[#0E4F4A] shrink-0" aria-hidden="true" />
          <label htmlFor="header-location" className="sr-only">
            Location
          </label>
          <select
            id="header-location"
            aria-label="Location"
            value={locationId}
            onChange={(e) => onChangeLocation(e.target.value as LocationId)}
            className="bg-transparent text-[13.5px] font-medium text-[#0C302A] focus:outline-none cursor-pointer pr-1"
          >
            {LOCATION_LIST.map((loc) => (
              <option key={loc.id} value={loc.id}>
                {loc.name[lang]}
              </option>
            ))}
          </select>
        </div>

        {/* Language selector */}
        <div className="inline-flex items-center gap-1 border border-[#C9D0C8] bg-[#F8F8F6] rounded-full px-2.5 h-[38px] shrink-0">
          <Globe size={14} className="text-[#526762] hidden sm:inline shrink-0" aria-hidden="true" />
          <label htmlFor="header-lang" className="sr-only">
            Language
          </label>
          <select
            id="header-lang"
            aria-label="Language"
            value={lang}
            onChange={(e) => onChangeLang(e.target.value as Lang)}
            className="bg-transparent text-[13px] sm:text-[13.5px] font-medium text-[#0C302A] focus:outline-none cursor-pointer leading-normal whitespace-nowrap"
          >
            <option value="en">EN</option>
            <option value="hi">हिन्दी</option>
            <option value="te">తెలుగు</option>
          </select>
        </div>

        <EmergencyButton lang={lang} />
        <ProfileDropdown user={user} lang={lang} onSignOut={onSignOut} />
      </div>
    </header>
  );
}
