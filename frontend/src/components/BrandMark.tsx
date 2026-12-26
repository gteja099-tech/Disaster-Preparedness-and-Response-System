export function BrandMark({
  light = false,
  compact = false,
}: {
  light?: boolean;
  compact?: boolean;
}) {
  const stroke = light ? '#F1EEE8' : '#0E4F4A';
  const accent = light ? '#D9B35F' : '#0C302A';

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="28"
        height="28"
        viewBox="0 0 32 32"
        fill="none"
        aria-hidden="true"
        className="shrink-0"
      >
        <circle cx="16" cy="16" r="13.5" stroke={stroke} strokeWidth="1.45" opacity="0.55" />
        <path
          d="M16 4.5C18.5 10.5 21.5 13.5 27.5 16C21.5 18.5 18.5 21.5 16 27.5C13.5 21.5 10.5 18.5 4.5 16C10.5 13.5 13.5 10.5 16 4.5Z"
          stroke={stroke}
          strokeWidth="1.5"
          strokeLinejoin="round"
        />
        <circle cx="16" cy="16" r="2.2" fill={accent} />
      </svg>
      {!compact && (
        <span
          className="font-display font-extrabold tracking-[-0.035em] text-[1.32rem] leading-none"
          style={{ color: light ? '#F1EEE8' : '#0C302A' }}
        >
          Saathi
        </span>
      )}
    </span>
  );
}
