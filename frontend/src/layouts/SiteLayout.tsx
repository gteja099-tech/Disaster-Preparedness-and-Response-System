import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  LogOut,
  Menu,
  Phone,
  ShieldAlert,
  User,
  WifiOff,
  X,
} from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { TRANSLATION_STATUS } from '../i18n/messages';
import { useApp } from '../services/appContext';
import type { Lang } from '../types/api';

const PRIMARY_LINKS = [
  { to: '/', label: 'Home', end: true },
  { to: '/guides', label: 'Disaster Guides' },
  { to: '/plan', label: 'Family Plan' },
  { to: '/practice', label: 'Practice' },
  { to: '/assistant', label: 'AI Assistant' },
];

export function SiteLayout() {
  const { lang, setLang, user, logout, online, demoMode } = useApp();
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  async function handleSignOut() {
    await logout();
    setMenuOpen(false);
    navigate('/');
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#F1EEE8] text-[#0C302A]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[200] focus:bg-[#082F29] focus:text-[#F1EEE8] focus:px-4 focus:py-2 focus:rounded-full"
      >
        Skip to main content
      </a>

      {/* SECTION A — Editorial Navigation */}
      <header className="sticky top-0 z-50 bg-[#F1EEE8]/95 backdrop-blur-sm border-b border-[#C9D0C8]">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 h-[72px] flex items-center justify-between gap-4">
          <Link to="/" className="shrink-0" onClick={() => setMenuOpen(false)}>
            <BrandMark />
          </Link>

          <nav
            aria-label="Primary navigation"
            className="hidden xl:flex items-center gap-7"
          >
            {PRIMARY_LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `text-[15px] tracking-normal whitespace-nowrap transition-colors pb-1 border-b ${
                    isActive
                      ? 'text-[#0E4F4A] font-semibold border-[#0E4F4A]'
                      : 'text-[#526762] font-medium hover:text-[#0C302A] border-transparent'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden lg:flex items-center gap-3 shrink-0">
            <label htmlFor="header-lang" className="sr-only">
              Language
            </label>
            <select
              id="header-lang"
              aria-label="Language"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
              className="bg-transparent border border-[#C9D0C8] rounded-full px-3 py-1.5 text-[0.82rem] text-[#0C302A] hover:border-[#0E4F4A] cursor-pointer"
            >
              <option value="en">EN</option>
              <option value="hi">हिन्दी</option>
              <option value="te">తెలుగు</option>
            </select>

            <Link
              to="/alerts"
              className="text-[0.86rem] text-[#0C302A] hover:text-[#0E4F4A] whitespace-nowrap inline-flex items-center gap-1.5 px-2 py-1"
            >
              <ShieldAlert size={15} strokeWidth={1.6} aria-hidden="true" />
              Official Alerts
            </Link>

            <Link
              to="/alerts#emergency"
              className="inline-flex items-center gap-1.5 rounded-full bg-[#0E4F4A] hover:bg-[#082F29] text-[#F1EEE8] text-[0.84rem] font-medium px-4 py-2 whitespace-nowrap transition-colors"
            >
              <Phone size={14} strokeWidth={1.8} aria-hidden="true" />
              Emergency 112
            </Link>

            {user ? (
              <div className="flex items-center gap-2 pl-2 border-l border-[#C9D0C8]">
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-1.5 text-[0.85rem] font-medium text-[#0C302A] hover:text-[#0E4F4A] whitespace-nowrap"
                >
                  <User size={15} strokeWidth={1.6} aria-hidden="true" />
                  Dashboard
                </Link>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="p-2 text-[#526762] hover:text-[#0C302A] rounded-full cursor-pointer"
                  aria-label="Sign out"
                  title="Sign out"
                >
                  <LogOut size={16} strokeWidth={1.6} aria-hidden="true" />
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="text-[0.86rem] text-[#0C302A] hover:text-[#0E4F4A] whitespace-nowrap pl-2 border-l border-[#C9D0C8]"
              >
                Sign in
              </Link>
            )}
          </div>

          {/* Mobile / tablet toggle */}
          <div className="flex lg:hidden items-center gap-2">
            <Link
              to="/alerts#emergency"
              className="inline-flex items-center gap-1 rounded-full bg-[#0E4F4A] text-[#F1EEE8] text-[0.78rem] font-medium px-3 py-1.5 whitespace-nowrap"
            >
              <Phone size={13} strokeWidth={1.8} aria-hidden="true" />
              112
            </Link>
            <button
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-expanded={menuOpen}
              aria-label={menuOpen ? 'Close menu' : 'Open menu'}
              className="p-2 rounded-full border border-[#C9D0C8] text-[#0C302A] cursor-pointer"
            >
              {menuOpen ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>

        {/* Mobile navigation drawer */}
        {menuOpen && (
          <div className="lg:hidden bg-[#F1EEE8] border-t border-[#C9D0C8] px-5 py-6">
            <nav aria-label="Mobile navigation" className="flex flex-col divide-y divide-[#C9D0C8]">
              {PRIMARY_LINKS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={() => setMenuOpen(false)}
                  className="py-3.5 font-display font-bold text-[22px] tracking-[-0.02em] text-[#0C302A] flex items-center justify-between"
                >
                  {item.label}
                  <ArrowUpRight size={18} strokeWidth={1.4} />
                </NavLink>
              ))}
              <Link
                to="/alerts"
                onClick={() => setMenuOpen(false)}
                className="py-3.5 text-[0.95rem] text-[#0C302A] flex items-center justify-between"
              >
                Official Alerts
                <ShieldAlert size={16} />
              </Link>
              <Link
                to={user ? '/dashboard' : '/login'}
                onClick={() => setMenuOpen(false)}
                className="py-3.5 text-[0.95rem] text-[#0C302A] flex items-center justify-between"
              >
                {user ? 'Personal Dashboard' : 'Sign in / Register'}
                <User size={16} />
              </Link>
            </nav>
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <label htmlFor="mobile-lang" className="eyebrow">
                  Language
                </label>
                <select
                  id="mobile-lang"
                  value={lang}
                  onChange={(e) => setLang(e.target.value as Lang)}
                  className="bg-transparent border border-[#C9D0C8] rounded-full px-3 py-1.5 text-[0.85rem]"
                >
                  <option value="en">English</option>
                  <option value="hi">हिन्दी</option>
                  <option value="te">తెలుగు</option>
                </select>
              </div>
              {user && (
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="btn-outline text-[0.85rem] py-1.5 px-4"
                >
                  Sign out
                </button>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Unobtrusive status bar only when offline, dev-mock, or draft translation active */}
      {(!online || demoMode || !TRANSLATION_STATUS[lang].reviewed) && (
        <div className="bg-[#FCF4E3] border-b border-[#D69B2B]/50 text-[#824E00] text-[0.82rem]">
          <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-2 flex flex-wrap items-center gap-4">
            {!online && (
              <span className="inline-flex items-center gap-1.5 font-medium">
                <WifiOff size={14} aria-hidden="true" />
                Offline — private records are not cached.{' '}
                <Link to="/offline" className="underline">
                  Open saved guides
                </Link>
              </span>
            )}
            {demoMode && (
              <span className="inline-flex items-center gap-1.5 font-medium">
                <AlertTriangle size={14} aria-hidden="true" />
                Development preview mode — sample data active (not live backend writes).
              </span>
            )}
            {!TRANSLATION_STATUS[lang].reviewed && (
              <span>{TRANSLATION_STATUS[lang].label}</span>
            )}
          </div>
        </div>
      )}

      <main id="main-content" className="flex-1">
        <Outlet />
      </main>

      {/* SECTION G — Editorial Footer */}
      <footer className="bg-[#082F29] text-[#F1EEE8] on-dark">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-16 lg:py-20">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12 gap-12 pb-14 border-b border-[#F1EEE8]/15">
            <div className="lg:col-span-4 space-y-5">
              <BrandMark light />
              <p className="text-[#F1EEE8]/75 text-[0.94rem] max-w-sm leading-relaxed">
                A calm, evidence-grounded preparedness companion for households across
                India. Plan together, rehearse gaps privately, and verify before you act.
              </p>
              <div className="pt-2">
                <label htmlFor="footer-lang" className="eyebrow-light block mb-2">
                  Language
                </label>
                <select
                  id="footer-lang"
                  value={lang}
                  onChange={(e) => setLang(e.target.value as Lang)}
                  className="bg-transparent border border-[#F1EEE8]/30 rounded-full px-4 py-2 text-[0.88rem] text-[#F1EEE8]"
                >
                  <option value="en" className="text-[#0C302A]">English</option>
                  <option value="hi" className="text-[#0C302A]">हिन्दी (Draft)</option>
                  <option value="te" className="text-[#0C302A]">తెలుగు (Draft)</option>
                </select>
              </div>
            </div>

            <div className="lg:col-span-2 space-y-3">
              <h3 className="eyebrow-light mb-4">Prepare</h3>
              <ul className="space-y-2.5 text-[0.9rem] text-[#F1EEE8]/80">
                <li><Link to="/guides" className="hover:text-[#F1EEE8]">Disaster Guides</Link></li>
                <li><Link to="/plan/new" className="hover:text-[#F1EEE8]">Build Family Plan</Link></li>
                <li><Link to="/checklist" className="hover:text-[#F1EEE8]">Supply Checklist</Link></li>
                <li><Link to="/contacts" className="hover:text-[#F1EEE8]">Emergency Contacts</Link></li>
                <li><Link to="/first-aid" className="hover:text-[#F1EEE8]">First-Aid Awareness</Link></li>
                <li><Link to="/evacuation" className="hover:text-[#F1EEE8]">Evacuation Guidance</Link></li>
              </ul>
            </div>

            <div className="lg:col-span-3 space-y-3">
              <h3 className="eyebrow-light mb-4">Tools &amp; Practice</h3>
              <ul className="space-y-2.5 text-[0.9rem] text-[#F1EEE8]/80">
                <li><Link to="/practice/simulation" className="hover:text-[#F1EEE8]">Disaster Simulation</Link></li>
                <li><Link to="/practice/stress-test" className="hover:text-[#F1EEE8]">Preparedness Stress Test</Link></li>
                <li><Link to="/practice/memory" className="hover:text-[#F1EEE8]">Memory Challenge</Link></li>
                <li><Link to="/tools/kit-scanner" className="hover:text-[#F1EEE8]">Emergency Kit Scanner</Link></li>
                <li><Link to="/tools/misinformation" className="hover:text-[#F1EEE8]">Misinformation Checker</Link></li>
                <li><Link to="/tools/document-simplifier" className="hover:text-[#F1EEE8]">Document Simplifier</Link></li>
                <li><Link to="/tools/qr-card" className="hover:text-[#F1EEE8]">Emergency QR Card</Link></li>
                <li><Link to="/tools/budget" className="hover:text-[#F1EEE8]">Budget Planner</Link></li>
                <li><Link to="/tools/expiry" className="hover:text-[#F1EEE8]">Expiry Tracker</Link></li>
              </ul>
            </div>

            <div className="lg:col-span-3 space-y-3">
              <h3 className="eyebrow-light mb-4">Official &amp; Trust</h3>
              <ul className="space-y-2.5 text-[0.9rem] text-[#F1EEE8]/80">
                <li>
                  <Link to="/alerts" className="hover:text-[#F1EEE8] inline-flex items-center gap-1.5">
                    Official Alerts &amp; 112 <ArrowUpRight size={14} />
                  </Link>
                </li>
                <li>
                  <a href="https://ndma.gov.in/" target="_blank" rel="noopener noreferrer" className="hover:text-[#F1EEE8] inline-flex items-center gap-1.5">
                    NDMA India <ArrowUpRight size={14} />
                  </a>
                </li>
                <li>
                  <a href="https://mausam.imd.gov.in/" target="_blank" rel="noopener noreferrer" className="hover:text-[#F1EEE8] inline-flex items-center gap-1.5">
                    IMD Weather Warnings <ArrowUpRight size={14} />
                  </a>
                </li>
                <li><Link to="/help" className="hover:text-[#F1EEE8]">Help &amp; Verified Sources</Link></li>
                <li><Link to="/offline" className="hover:text-[#F1EEE8]">Offline Resources</Link></li>
                <li><Link to="/settings" className="hover:text-[#F1EEE8]">Privacy &amp; Accessibility</Link></li>
              </ul>
            </div>
          </div>

          <div className="pt-8 flex flex-col md:flex-row gap-4 md:items-center md:justify-between text-[0.82rem] text-[#F1EEE8]/60">
            <p className="max-w-2xl">
              Emergency disclaimer: Saathi provides preparedness guidance and practice drills
              only. It never issues official warnings, guarantees route safety, or replaces
              local authorities. In immediate danger, dial <strong>112</strong> or{' '}
              <strong>1077</strong>.
            </p>
            <p className="whitespace-nowrap">© {new Date().getFullYear()} Saathi Preparedness</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
