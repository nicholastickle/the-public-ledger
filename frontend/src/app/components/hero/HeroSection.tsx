'use client';

import { useEffect, useRef, useState } from 'react';
import type { ParliamentBill, ParliamentRegulation } from '../../types/parliament';
import { useBillVotes } from '../../lib/BillVotesContext';
import { boardBills } from '../board/DepartureBoardSection';
import BillDetailModal from '../cards/BillDetailModal';
import HeroFrameNav from '../navigation/HeroFrameNav';
import FiligreeCorner from '../ornamental/FiligreeCorner';
import HeroBillCarousel, { type HeroBillCarouselHandle } from './HeroBillCarousel';
import HeroBot from './HeroBot';

/** How many bills from the top of the Bill Board the card turns through. */
const SPOTLIGHT_COUNT = 5;

// Tailwind's `sm` breakpoint — wider windows resize too rarely, and too
// deliberately, to need their height locked.
const MOBILE_BREAKPOINT = 640;

/** The phone hero's height, captured once on landing and held fixed from
 *  then on. `svh` alone should already stop the hero resizing as the
 *  browser's address bar/toolbar shows and hides while scrolling, but real
 *  devices still slip through on some Chrome/Safari versions — so this
 *  locks the height in JS as a hard backstop. Only a genuine width change
 *  (device rotation, an actual window resize) triggers a re-measure; a
 *  height-only change from the toolbar toggling is ignored. Returns `null`
 *  on the server and at desktop widths, where plain
 *  `svh` already holds steady and no lock is wanted. */
function useLockedMobileHeroHeight(): number | null {
  const [height, setHeight] = useState<number | null>(null);

  useEffect(() => {
    let lastWidth = window.innerWidth;

    const capture = () => {
      lastWidth = window.innerWidth;
      setHeight(lastWidth < MOBILE_BREAKPOINT ? window.innerHeight : null);
    };

    capture();

    const handleResize = () => {
      if (window.innerWidth !== lastWidth) capture();
    };

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  return height;
}

interface Props {
  bills: ParliamentBill[];
  regulations: ParliamentRegulation[];
}

export default function HeroSection({ bills, regulations }: Props) {
  const lockedHeight = useLockedMobileHeroHeight();
  const { votedMap, castVote } = useBillVotes();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const carouselRef = useRef<HeroBillCarouselHandle>(null);

  const board = boardBills(bills);
  const spotlight = board.bills.slice(0, SPOTLIGHT_COUNT);
  const selectedBill = spotlight.find(b => b.id === selectedId);
  // Counts are only quoted when both are live — never off the demo data.
  const pendingRegulations = regulations.filter(r => r.status === 'pending').length;
  const hasCounts = bills.length > 0 && pendingRegulations > 0;

  return (
    // svh, not dvh: dvh tracks the browser chrome's actual on-screen height,
    // which changes as the address bar hides/shows while scrolling — the
    // hero would grow and shrink under your thumb and shove every section
    // below it up and down. svh is the CSS-only fallback for the first paint;
    // `lockedHeight` (see above) then pins the exact pixel height measured on
    // landing so the hero holds steady even where a device's svh support
    // still drifts with the toolbar.
    <section
      className="overflow-hidden relative flex flex-col min-h-svh"
      style={{ backgroundColor: 'var(--color-ledger-bg)', ...(lockedHeight ? { minHeight: `${lockedHeight}px` } : null) }}
    >
      {/* Parliament timelapse, framed so the clock tower stands behind the bill card */}
      <video className="hero-video" autoPlay loop muted playsInline aria-hidden="true">
        <source src="/videos/parliament-timelapse.mp4" type="video/mp4" />
      </video>
      {/* Legibility scrim — darkest on the left where the copy sits */}
      <div className="absolute inset-0 pointer-events-none hero-video-scrim" aria-hidden="true" />

      <div className="relative z-10 max-w-[1900px] mx-auto p-xs sm:p-md xl:p-xl flex-1 flex flex-col w-full">
        <div className="ledger-frame relative flex-1 flex flex-col">
          {/* Filigree corners */}
          <div className="absolute top-0 left-0 -translate-x-[2px] -translate-y-[2px]"><FiligreeCorner /></div>
          <div className="absolute top-0 right-0 translate-x-[2px] -translate-y-[2px]"><FiligreeCorner flipH /></div>
          <div className="absolute bottom-0 left-0 -translate-x-[2px] translate-y-[2px]"><FiligreeCorner flipV /></div>
          <div className="absolute bottom-0 right-0 translate-x-[2px] translate-y-[2px]"><FiligreeCorner flipH flipV /></div>

          {/* Dark top-fade — guarantees nav legibility over bright sky in the video */}
          <div className="hero-frame-topfade" aria-hidden="true" />

          <div className="relative z-10 px-md py-sm sm:px-lg sm:py-lg xl:px-3xl xl:py-xl flex-1 flex flex-col">
            <HeroFrameNav />

            <div className="hero-split">
              <div className="hero-copy">
                <h1 className="ledger-headline hero-copy__headline hero-ink-shadow">
                  Parliament is voting.
                  <br />
                  How would you?
                </h1>
                <p className="hero-copy__lede hero-ink-shadow">
                  {hasCounts ? (
                    <>
                      There are <strong>{bills.length} bills</strong> and{' '}
                      <strong>{pendingRegulations} {pendingRegulations === 1 ? 'regulation' : 'regulations'}</strong> in
                      Parliament right now. Follow every one, and see how Grok would vote.
                    </>
                  ) : (
                    'Follow every bill and regulation through Westminster, and see how Grok would vote.'
                  )}
                </p>
                <button type="button" className="btn-vote-hero" onClick={() => carouselRef.current?.focusVote()}>
                  Vote now
                  <span aria-hidden="true">→</span>
                </button>
                <HeroBot className="hero-copy__bot" />
              </div>

              <HeroBillCarousel
                ref={carouselRef}
                bills={spotlight}
                votes={board.votes}
                votedMap={votedMap}
                onVote={castVote}
                onSelect={setSelectedId}
                suspended={selectedBill !== undefined}
              />
            </div>
          </div>
        </div>
      </div>

      {selectedBill && (
        <BillDetailModal
          bill={selectedBill}
          votes={board.votes[selectedBill.id]}
          voted={votedMap[selectedBill.id] ?? null}
          onVote={choice => castVote(selectedBill.id, choice)}
          onClose={() => setSelectedId(null)}
        />
      )}
    </section>
  );
}
