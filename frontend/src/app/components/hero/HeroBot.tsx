import { useId } from 'react';

/** The top-hatted bot beside the hero headline. Drawn as separate layers so
 *  the eyes, hat and ball can each move: the eyes lead a glance and the hat
 *  follows it round the head. All motion is CSS (`.hero-bot*` in globals.css)
 *  and stops under `prefers-reduced-motion`. Decorative, so hidden from
 *  assistive tech. */
export default function HeroBot({ className = '' }: { className?: string }) {
  const faceClip = useId();

  return (
    <svg className={`hero-bot ${className}`.trim()} viewBox="0 0 240 300" aria-hidden="true" focusable="false">
      <clipPath id={faceClip}>
        <circle cx="120" cy="205" r="86" />
      </clipPath>
      <g className="hero-bot__head">
        <circle cx="120" cy="205" r="86" fill="#ffffff" />
        {/* Keeps the eyes on the ball as they slide round its edge. */}
        <g clipPath={`url(#${faceClip})`}>
          <g className="hero-bot__eyes">
            <rect className="hero-bot__eye" x="140" y="174" width="19" height="42" rx="9.5" />
            <rect className="hero-bot__eye" x="180" y="168" width="17" height="38" rx="8.5" />
          </g>
        </g>
        <g className="hero-bot__hat">
          <g transform="translate(0 16) rotate(-8 120 130)">
            <path d="M56 24 Q116 8 176 24 L166 124 Q118 138 68 124 Z" fill="#0d0d0d" />
            <path d="M138 15 Q160 18 176 24 L166 124 Q154 128 140 130 Z" fill="#242424" />
            <path d="M65 94 Q117 108 169 94 L166 124 Q118 138 68 124 Z" fill="#2b2b2b" />
            <ellipse cx="116" cy="24" rx="60" ry="9" fill="#1b1b1b" />
            <path d="M14 122 Q20 112 66 116 Q118 130 168 116 Q214 112 220 122 Q196 148 117 148 Q38 148 14 122 Z" fill="#111111" />
            <path d="M14 122 Q38 142 117 142 Q196 142 220 122" fill="none" stroke="#3a3a3a" strokeWidth="2.5" strokeLinecap="round" />
          </g>
        </g>
      </g>
    </svg>
  );
}
