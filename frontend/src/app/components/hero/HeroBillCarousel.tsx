'use client';

import { useImperativeHandle, useRef, useState, useSyncExternalStore, type Ref } from 'react';
import type { ParliamentBill } from '../../types/parliament';
import type { VoteChoice } from '../../lib/BillVotesContext';
import type { GovVote } from '../../lib/mockVotes';
import { billAiTally, billGovVote, isVoteOpen, type BillVotes } from '../board/DepartureBoardSection';
import { houseAndStage } from '../cards/BillCard';
import { billDisplayTitle, formatVotes } from '../../lib/utils';
import BookmarkButton from '../cards/BookmarkButton';
import HouseBadge from '../ui/HouseBadge';

/** Shortest horizontal swipe, in px, that turns the card. */
const SWIPE_THRESHOLD = 50;

const REDUCED_MOTION = '(prefers-reduced-motion: reduce)';

function subscribeReducedMotion(onChange: () => void) {
  const mq = window.matchMedia?.(REDUCED_MOTION);
  mq?.addEventListener('change', onChange);
  return () => mq?.removeEventListener('change', onChange);
}

function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribeReducedMotion,
    () => window.matchMedia?.(REDUCED_MOTION).matches ?? false,
    () => false,
  );
}

/** Where slide `i` of `n` sits on the endless track when the track is at
 *  `pos`. Every slide takes the copy of its position nearest the current one,
 *  so its neighbours are always in place on both sides and the last card runs
 *  straight on to the first. With only two slides there is one neighbour to
 *  share, so it goes wherever the last move (`dir`) needs it. */
export function slideSlot(i: number, n: number, pos: number, dir: 1 | -1): number {
  const lowest = n === 2 ? (dir > 0 ? pos - 1 : pos) : pos - Math.floor(n / 2);
  return lowest + ((((i - lowest) % n) + n) % n);
}

export interface HeroBillCarouselHandle {
  /** Brings the current card's vote buttons into view and focuses them. */
  focusVote: () => void;
}

interface Props {
  bills: ParliamentBill[];
  votes: Record<number, BillVotes>;
  votedMap: Record<number, VoteChoice>;
  onVote: (id: number, choice: VoteChoice) => void;
  onSelect: (id: number) => void;
  /** Holds the rotation, e.g. while a bill's detail is open over it. */
  suspended?: boolean;
  ref?: Ref<HeroBillCarouselHandle>;
}

function TallyRow({ label, ayes, noes }: { label: string; ayes: number; noes: number }) {
  return (
    <tr>
      <th scope="row">{label}</th>
      <td>{formatVotes(ayes)}</td>
      <td>{formatVotes(noes)}</td>
    </tr>
  );
}

function ParliamentRow({ gov }: { gov: GovVote }) {
  if (gov.status === 'voted') return <TallyRow label="Parliament" ayes={gov.for ?? 0} noes={gov.against ?? 0} />;
  return (
    <tr>
      <th scope="row">Parliament</th>
      <td colSpan={2} className="hero-tally__note">{gov.status === 'nod' ? 'Agreed, no vote' : 'No vote yet'}</td>
    </tr>
  );
}

function Arrow({ direction, onClick }: { direction: 'prev' | 'next'; onClick: () => void }) {
  return (
    <button
      type="button"
      className={`hero-carousel__arrow hero-carousel__arrow--${direction}`}
      aria-label={direction === 'prev' ? 'Previous bill' : 'Next bill'}
      onClick={onClick}
    >
      <svg width="28" height="28" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d={direction === 'prev' ? 'M15 5l-7 7 7 7' : 'M9 5l7 7-7 7'}
          stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round"
        />
      </svg>
    </button>
  );
}

/** The hero's rotating bill card. Every card is rendered up front on one
 *  track, so turning to the next is a slide rather than a swap. The countdown
 *  bar is the timer: its CSS animation runs for the card's time on screen,
 *  pauses with it, and turns the card when it ends. */
export default function HeroBillCarousel({ bills, votes, votedMap, onVote, onSelect, suspended = false, ref }: Props) {
  const n = bills.length;
  const [{ pos, dir }, setTrack] = useState<{ pos: number; dir: 1 | -1 }>({ pos: 0, dir: 1 });
  /** Bumped to start the current card's countdown again. */
  const [round, setRound] = useState(0);
  const [stopped, setStopped] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const reducedMotion = useReducedMotion();
  const currentRef = useRef<HTMLDivElement>(null);
  const touchStart = useRef<{ x: number; y: number } | null>(null);

  const rotates = n > 1 && !reducedMotion;
  const running = rotates && !stopped && !hovered && !focused && !suspended;
  const current = ((pos % n) + n) % n;

  const turn = (by: 1 | -1) => {
    if (n > 1) setTrack(t => ({ pos: t.pos + by, dir: by }));
  };

  const cast = (id: number, choice: VoteChoice) => {
    onVote(id, choice);
    // Vote now holds the card while its buttons have focus; voting lets go.
    setFocused(false);
    setRound(r => r + 1);
    // The buttons give way to the recorded vote, so focus moves on to it
    // rather than being dropped back to the top of the page.
    requestAnimationFrame(() =>
      currentRef.current?.querySelector<HTMLElement>('[role="status"]')?.focus({ preventScroll: true }),
    );
  };

  useImperativeHandle(ref, () => ({
    focusVote() {
      const target = currentRef.current?.querySelector<HTMLElement>('.hero-vote-btn, [role="status"]');
      if (!target) return;
      setRound(r => r + 1);
      target.focus({ preventScroll: true });
      setFocused(true);
      target.scrollIntoView?.({ behavior: reducedMotion ? 'auto' : 'smooth', block: 'nearest' });
    },
  }), [reducedMotion]);

  if (n === 0) return null;

  return (
    <div
      className="hero-carousel"
      role="group"
      aria-roledescription="carousel"
      aria-label="Bills in Parliament"
      onPointerEnter={e => e.pointerType === 'mouse' && setHovered(true)}
      onPointerLeave={() => setHovered(false)}
      onFocus={e => e.target.matches(':focus-visible') && setFocused(true)}
      onBlur={e => !e.currentTarget.contains(e.relatedTarget) && setFocused(false)}
      onTouchStart={e => {
        touchStart.current = { x: e.touches[0].clientX, y: e.touches[0].clientY };
      }}
      onTouchEnd={e => {
        const start = touchStart.current;
        touchStart.current = null;
        if (!start) return;
        const dx = e.changedTouches[0].clientX - start.x;
        const dy = e.changedTouches[0].clientY - start.y;
        if (Math.abs(dx) > SWIPE_THRESHOLD && Math.abs(dx) > Math.abs(dy) * 1.5) turn(dx < 0 ? 1 : -1);
      }}
    >
      {n > 1 && <Arrow direction="prev" onClick={() => turn(-1)} />}

      <div className="hero-carousel__card">
        {rotates && (
          <div className="hero-carousel__timer" aria-hidden="true">
            <div
              key={`${pos}:${round}`}
              className="hero-carousel__bar"
              data-testid="hero-countdown"
              style={{ animationPlayState: running ? 'running' : 'paused' }}
              onAnimationEnd={() => turn(1)}
            />
          </div>
        )}

        <div className="hero-carousel__window">
          <div className="hero-carousel__track" style={{ transform: `translateX(${-pos * 100}%)` }}>
            {bills.map((bill, i) => {
              const title = billDisplayTitle(bill);
              const myVote = votedMap[bill.id];
              const ai = billAiTally(bill);
              const isCurrent = i === current;
              return (
                <div
                  key={bill.id}
                  ref={isCurrent ? currentRef : undefined}
                  className="hero-slide"
                  role="group"
                  aria-roledescription="slide"
                  aria-label={title}
                  inert={!isCurrent}
                  style={{ left: `${slideSlot(i, n, pos, dir) * 100}%` }}
                >
                  <div className="hero-slide__head">
                    <div className="min-w-0 flex-1">
                      <h2 className="hero-slide__title">
                        <button type="button" onClick={() => onSelect(bill.id)}>{title}</button>
                      </h2>
                      <p className="hero-slide__stage">
                        <HouseBadge house={bill.originating_house} size={22} />
                        {houseAndStage(bill)}
                      </p>
                    </div>
                    <BookmarkButton title={title} />
                  </div>

                  <table className="hero-tally">
                    <caption className="sr-only">Votes so far on {title}</caption>
                    <thead>
                      <tr>
                        <th scope="col"><span className="sr-only">Who voted</span></th>
                        <th scope="col">Aye</th>
                        <th scope="col">No</th>
                      </tr>
                    </thead>
                    <tbody>
                      <TallyRow
                        label="The public"
                        ayes={(votes[bill.id]?.shadowAyes ?? 0) + (myVote === 'for' ? 1 : 0)}
                        noes={(votes[bill.id]?.shadowNoes ?? 0) + (myVote === 'against' ? 1 : 0)}
                      />
                      <TallyRow label="AI models" ayes={ai.for} noes={ai.against} />
                      <ParliamentRow gov={billGovVote(bill)} />
                    </tbody>
                  </table>

                  {myVote || !isVoteOpen(bill) ? (
                    <p className="hero-slide__voted" role="status" tabIndex={-1}>
                      {myVote ? `You voted ${myVote === 'for' ? 'Aye' : 'No'}` : 'Voting has closed'}
                    </p>
                  ) : (
                    <div className="hero-slide__vote">
                      <button type="button" className="hero-vote-btn" aria-label={`Vote Aye on ${title}`} onClick={() => cast(bill.id, 'for')}>Aye</button>
                      <button type="button" className="hero-vote-btn" aria-label={`Vote No on ${title}`} onClick={() => cast(bill.id, 'against')}>No</button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {rotates && (
          <button
            type="button"
            className="hero-carousel__pause"
            aria-label={stopped ? 'Start rotating bills' : 'Pause rotating bills'}
            onClick={() => setStopped(v => !v)}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
              <path d={stopped ? 'M4 2l10 6-10 6z' : 'M3 2h4v12H3zM9 2h4v12H9z'} />
            </svg>
          </button>
        )}
      </div>

      {n > 1 && <Arrow direction="next" onClick={() => turn(1)} />}
    </div>
  );
}
