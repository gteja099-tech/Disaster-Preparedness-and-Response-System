import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { NAV_COPY } from '../../i18n/messages';
import type { Lang } from '../../types/api';

function PreparednessIllustration() {
  return (
    <svg
      viewBox="0 0 320 220"
      fill="none"
      aria-hidden="true"
      className="w-full h-auto max-w-[310px] select-none"
    >
      {/* Subtle ambient weather arcs */}
      <circle cx="165" cy="112" r="88" stroke="#E6F2ED" strokeOpacity="0.14" strokeWidth="1.5" strokeDasharray="4 6" />
      <circle cx="165" cy="112" r="68" stroke="#E6F2ED" strokeOpacity="0.2" strokeWidth="1.2" />

      {/* Ground horizon */}
      <path d="M36 176h254" stroke="#E6F2ED" strokeOpacity="0.32" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M62 186h202" stroke="#E6F2ED" strokeOpacity="0.18" strokeWidth="1.2" strokeLinecap="round" />

      {/* Protected shield arch */}
      <path
        d="M165 30c34 15 62 18 72 22 0 58-22 96-72 118-50-22-72-60-72-118 10-4 38-7 72-22Z"
        fill="#0C3B36"
        stroke="#A3D2C3"
        strokeOpacity="0.65"
        strokeWidth="1.8"
      />

      {/* Safe home silhouette inside shield */}
      <path
        d="M126 108l39-30 39 30v42a4 4 0 0 1-4 4h-70a4 4 0 0 1-4-4v-42Z"
        fill="#F1EEE8"
        fillOpacity="0.96"
      />
      <path
        d="M119 111l46-36 46 36"
        stroke="#D9B35F"
        strokeWidth="4.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Door */}
      <rect x="155" y="122" width="20" height="32" rx="3" fill="#0E4F4A" />
      <circle cx="170" cy="139" r="1.8" fill="#D9B35F" />
      {/* Warm windows */}
      <rect x="135" y="114" width="13" height="13" rx="2" fill="#D9B35F" fillOpacity="0.72" />
      <rect x="182" y="114" width="13" height="13" rx="2" fill="#D9B35F" fillOpacity="0.72" />

      {/* Checkmark readiness badge */}
      <circle cx="222" cy="64" r="18" fill="#E6F2ED" />
      <path d="M214.5 64.5l5 5 10.5-11" stroke="#0E4F4A" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />

      {/* Calm weather elements left side */}
      <path d="M48 82h38a8 8 0 0 0 1-16 12 12 0 0 0-22-3 9 9 0 0 0-17 19Z" fill="#E6F2ED" fillOpacity="0.18" />
      <path d="M56 96l-3 7M68 96l-3 7M80 96l-3 7" stroke="#A3D2C3" strokeOpacity="0.55" strokeWidth="1.8" strokeLinecap="round" />
      {/* Calm leaf/tree accent right side */}
      <rect x="255" y="148" width="4" height="28" rx="2" fill="#A3D2C3" fillOpacity="0.45" />
      <circle cx="257" cy="138" r="14" fill="#A3D2C3" fillOpacity="0.22" stroke="#A3D2C3" strokeOpacity="0.45" strokeWidth="1.2" />
    </svg>
  );
}

export function WelcomeBanner({
  lang,
  hasPlan,
}: {
  lang: Lang;
  hasPlan: boolean;
}) {
  const nc = NAV_COPY[lang];
  const primaryTo = hasPlan ? '/plan' : '/plan/new';
  const primaryLabel = hasPlan
    ? lang === 'hi'
      ? 'मेरी योजना जारी रखें'
      : lang === 'te'
      ? 'నా ప్రణాళికను కొనసాగించండి'
      : 'Continue my family plan'
    : nc.heroPrimaryCta;

  return (
    <section
      aria-labelledby="welcome-heading"
      className="relative overflow-hidden rounded-[18px] bg-[#0E4F4A] text-white on-dark border border-[#0B403C] shadow-[0_8px_24px_rgba(12,48,42,0.12)] px-6 py-8 sm:px-9 sm:py-9 lg:px-11 lg:py-10 min-h-[250px] flex items-center"
    >
      <div className="w-full grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        <div className="lg:col-span-7 space-y-4">
          <h1
            id="welcome-heading"
            className="font-display font-extrabold text-[28px] sm:text-[34px] lg:text-[36px] leading-[1.15] tracking-[-0.025em] text-white"
          >
            {lang === 'hi'
              ? 'आज तैयार रहें।\nकल के लिए सुरक्षित रहें।'
              : lang === 'te'
              ? 'ఈరోజు సిద్ధంగా ఉండండి.\nరేపటి కోసం సురక్షితంగా ఉండండి.'
              : (
                <>
                  Prepare today.
                  <br />
                  Stay ready for tomorrow.
                </>
              )}
          </h1>
          <p className="text-[15.5px] sm:text-[16.5px] leading-[1.6] text-[#E6F2ED]/88 max-w-xl">
            {lang === 'hi'
              ? 'अपनी पारिवारिक आपात योजना बनाएँ, सुरक्षा गाइड देखें और भरोसेमंद आपदा तैयारी जानकारी एक स्थान पर पाएँ।'
              : lang === 'te'
              ? 'మీ కుటుంబ అత్యవసర ప్రణాళికను రూపొందించండి, భద్రతా గైడ్‌లను చూడండి మరియు నమ్మకమైన విపత్తు సిద్ధత సమాచారాన్ని ఒకే చోట పొందండి.'
              : 'Create your family emergency plan, explore safety guides and get trusted disaster preparedness information in one place.'}
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link to={primaryTo} className="btn-cream">
              {primaryLabel}
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
            <Link to="/guides" className="btn-outline-light">
              Explore disaster guides
            </Link>
          </div>
        </div>

        <div className="hidden lg:flex lg:col-span-5 justify-end">
          <PreparednessIllustration />
        </div>
      </div>
    </section>
  );
}
