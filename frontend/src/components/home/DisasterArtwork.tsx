import type { Hazard } from '../../types/api';

export function DisasterArtwork({
  hazard,
  size = 44,
}: {
  hazard: Hazard;
  size?: number;
}) {
  switch (hazard) {
    case 'flood':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <rect x="9" y="13" width="12" height="17" rx="2" fill="#DCEAE6" stroke="#0E4F4A" strokeWidth="1.8" />
          <path d="M13 18h4M13 22h4" stroke="#0E4F4A" strokeWidth="1.6" strokeLinecap="round" />
          <rect x="25" y="9" width="14" height="21" rx="2" fill="#FFFFFF" stroke="#0E4F4A" strokeWidth="1.8" />
          <path d="M29 14h6M29 18h6M29 22h6" stroke="#0E4F4A" strokeWidth="1.6" strokeLinecap="round" />
          <path d="M5 32c3.2-2.4 6.3-2.4 9.5 0s6.3 2.4 9.5 0 6.3-2.4 9.5 0 6.3 2.4 9.5 0" stroke="#0E4F4A" strokeWidth="2" strokeLinecap="round" />
          <path d="M5 37.5c3.2-2.4 6.3-2.4 9.5 0s6.3 2.4 9.5 0 6.3-2.4 9.5 0 6.3 2.4 9.5 0" stroke="#3D7F79" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      );
    case 'cyclone':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <circle cx="24" cy="24" r="14" fill="#E6F2ED" />
          <path d="M24 9c9 0 15 6.5 15 15 0 3.2-1 6.2-2.7 8.7" stroke="#0E4F4A" strokeWidth="2.1" strokeLinecap="round" />
          <path d="M24 39c-9 0-15-6.5-15-15 0-3.2 1-6.2 2.7-8.7" stroke="#0E4F4A" strokeWidth="2.1" strokeLinecap="round" />
          <path d="M24 14.5c5.5 0 9.5 4.1 9.5 9.5 0 3.1-1.5 5.9-3.9 7.6" stroke="#2D756F" strokeWidth="1.9" strokeLinecap="round" />
          <path d="M24 33.5c-5.5 0-9.5-4.1-9.5-9.5 0-3.1 1.5-5.9 3.9-7.6" stroke="#2D756F" strokeWidth="1.9" strokeLinecap="round" />
          <circle cx="24" cy="24" r="3.6" fill="#FFFFFF" stroke="#0E4F4A" strokeWidth="2" />
        </svg>
      );
    case 'earthquake':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <path d="M6 25h36v13a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3V25Z" fill="#EFE7DA" stroke="#6B532B" strokeWidth="1.8" strokeLinejoin="round" />
          <path d="M13 25l4.5-6 5 4.5 5.5-8 5 9.5" stroke="#6B532B" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" fill="none" />
          <path d="M25 25l-4 5.5 5 3-3.5 7.5" stroke="#6B532B" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M10 31h7M31 32h7" stroke="#9B8258" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
      );
    case 'fire':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <path d="M24 8c2.2 4.8 9 9.2 9 18.2 0 6.3-4.1 11.8-9 13.8-4.9-2-9-7.5-9-13.8 0-3.4 1.3-6.4 3.2-8.8.4 2.1 1.6 3.5 2.8 4.2-.2-5.1 1.1-9.6 3-13.6Z" fill="#FDE4E1" stroke="#B42318" strokeWidth="1.9" strokeLinejoin="round" />
          <path d="M24 23c1.6 2.8 4.5 4.8 4.5 8.5a4.5 4.5 0 0 1-9 0c0-2.6 1.5-4.7 2.8-6.1.3 1.1.9 1.9 1.7 2.4V23Z" fill="#E6594C" />
        </svg>
      );
    case 'landslide':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <path d="M6 39L19 13l9 15 4-6 10 17H6Z" fill="#E9ECE5" stroke="#455B46" strokeWidth="1.8" strokeLinejoin="round" />
          <path d="M19 13l4.2 7.2L19 23l-3.6-2.8L19 13Z" fill="#FFFFFF" opacity="0.7" />
          <circle cx="33" cy="31" r="2.7" fill="#C9D2C4" stroke="#455B46" strokeWidth="1.6" />
          <circle cx="39" cy="36.5" r="2.4" fill="#C9D2C4" stroke="#455B46" strokeWidth="1.6" />
          <circle cx="29" cy="36.8" r="1.9" fill="#455B46" />
          <path d="M26 24l4.5 3.5" stroke="#455B46" strokeWidth="1.6" strokeLinecap="round" strokeDasharray="2 2.5" />
        </svg>
      );
    case 'severe_storm':
      return (
        <svg width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true">
          <path d="M14 26h20.5a6.5 6.5 0 0 0 .8-12.95A9.5 9.5 0 0 0 17 11.4a7.5 7.5 0 0 0-3 14.6Z" fill="#E8EEF2" stroke="#364C5A" strokeWidth="1.8" strokeLinejoin="round" />
          <path d="M25.5 22l-4.5 8h4.5l-2.5 8 7.5-10h-4.5l2.5-6h-3Z" fill="#D9B35F" stroke="#7E5D1A" strokeWidth="1.4" strokeLinejoin="round" />
          <path d="M14 31l-2.5 6M34 31l-2.5 6" stroke="#364C5A" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      );
  }
}
