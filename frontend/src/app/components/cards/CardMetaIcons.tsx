/** Small line icons for the bill/regulation card footer row — stroke-only,
 *  `currentColor`, same weight as InfoTip's "i" glyph so they read as one
 *  icon family across the board. */

export function StageIcon() {
  return (
    <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">
      <path d="M3 1.5v13" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
      <path
        d="M3 2.3c1.4-1 2.8-1 4.2 0s2.8 1 4.2 0v5.3c-1.4 1-2.8 1-4.2 0s-2.8-1-4.2 0Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function ProcedureIcon() {
  return (
    <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">
      <rect x="3" y="1.5" width="10" height="13" rx="1.2" fill="none" stroke="currentColor" strokeWidth="1.2" />
      <path d="M5.5 5h5M5.5 8h5M5.5 11h3" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
    </svg>
  );
}
