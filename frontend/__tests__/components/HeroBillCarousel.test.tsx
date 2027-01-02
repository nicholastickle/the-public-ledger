import { createRef, useState } from 'react';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import HeroBillCarousel, { slideSlot, type HeroBillCarouselHandle } from '@/app/components/hero/HeroBillCarousel';
import type { ParliamentBill } from '@/app/types/parliament';
import type { VoteChoice } from '@/app/lib/BillVotesContext';

const bill = (id: number): ParliamentBill => ({
  id, short_title: `Bill ${id}`, long_title: null, originating_house: 'Lords', current_house: 'Commons',
  current_stage_name: '2nd reading', is_act: false, is_defeated: false, bill_withdrawn: null,
  parliament_last_update: null, detail_url: null,
});
const BILLS = [1, 2, 3, 4, 5].map(bill);

function Harness({ bills = BILLS, onSelect = () => {}, suspended, handle }: {
  bills?: ParliamentBill[]; onSelect?: (id: number) => void; suspended?: boolean; handle?: React.Ref<HeroBillCarouselHandle>;
}) {
  const [votedMap, setVoted] = useState<Record<number, VoteChoice>>({});
  return (
    <HeroBillCarousel
      ref={handle} bills={bills} votes={{}} votedMap={votedMap} onSelect={onSelect} suspended={suspended}
      onVote={(id, choice) => setVoted(v => ({ ...v, [id]: choice }))}
    />
  );
}

const slides = () => [...document.querySelectorAll<HTMLElement>('.hero-slide')];
const shown = () => slides().filter(s => !s.hasAttribute('inert')).map(s => s.getAttribute('aria-label'));
const bar = () => screen.getByTestId('hero-countdown');
/** jsdom has no AnimationEvent, so React listens for the prefixed name there. */
const endCountdown = () => fireEvent(bar(), new Event('webkitAnimationEnd', { bubbles: true }));

afterEach(() => vi.unstubAllGlobals());

describe('slideSlot', () => {
  it.each([2, 3, 4, 5])('has the next and previous of %i slides in place before every move', n => {
    for (let pos = -7; pos <= 7; pos++) {
      for (const dir of [1, -1] as const) {
        // After a move of `dir`, both the card arriving and the one leaving
        // must be where the track expects them.
        for (const p of [pos, pos - dir]) {
          expect(slideSlot(((p % n) + n) % n, n, pos, dir)).toBe(p);
        }
      }
    }
  });
});

describe('HeroBillCarousel', () => {
  it('loads every card up front but exposes only the current one', () => {
    render(<Harness />);
    expect(slides()).toHaveLength(5);
    expect(shown()).toEqual(['Bill 1']);
  });

  it('turns when the countdown ends, and wraps round both ends', () => {
    render(<Harness />);
    endCountdown();
    expect(shown()).toEqual(['Bill 2']);
    fireEvent.click(screen.getByRole('button', { name: 'Previous bill' }));
    fireEvent.click(screen.getByRole('button', { name: 'Previous bill' }));
    expect(shown()).toEqual(['Bill 5']);
    fireEvent.click(screen.getByRole('button', { name: 'Next bill' }));
    expect(shown()).toEqual(['Bill 1']);
  });

  it('holds the countdown when paused and while suspended', () => {
    const { rerender } = render(<Harness />);
    expect(bar().style.animationPlayState).toBe('running');
    fireEvent.click(screen.getByRole('button', { name: 'Pause rotating bills' }));
    expect(bar().style.animationPlayState).toBe('paused');
    fireEvent.click(screen.getByRole('button', { name: 'Start rotating bills' }));
    expect(bar().style.animationPlayState).toBe('running');
    rerender(<Harness suspended />);
    expect(bar().style.animationPlayState).toBe('paused');
  });

  it('records a vote against that bill alone and counts it', () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole('button', { name: 'Vote No on Bill 1' }));
    expect(screen.getByText('You voted No')).toBeInTheDocument();
    expect(slides()[0].querySelector('tbody tr')!.textContent).toBe('The public01');
    fireEvent.click(screen.getByRole('button', { name: 'Next bill' }));
    expect(screen.getByRole('button', { name: 'Vote Aye on Bill 2' })).toBeInTheDocument();
  });

  it('moves focus to the vote buttons on request', () => {
    const handle = createRef<HeroBillCarouselHandle>();
    render(<Harness handle={handle} />);
    act(() => handle.current!.focusVote());
    expect(screen.getByRole('button', { name: 'Vote Aye on Bill 1' })).toHaveFocus();
    expect(bar().style.animationPlayState).toBe('paused');
  });

  it('turns on a sideways swipe but not a scroll', () => {
    render(<Harness />);
    const root = screen.getByRole('group', { name: 'Bills in Parliament' });
    const swipe = (dx: number, dy: number) => {
      fireEvent.touchStart(root, { touches: [{ clientX: 200, clientY: 200 }] });
      fireEvent.touchEnd(root, { changedTouches: [{ clientX: 200 + dx, clientY: 200 + dy }] });
    };
    swipe(-80, 120);
    expect(shown()).toEqual(['Bill 1']);
    swipe(-80, 5);
    expect(shown()).toEqual(['Bill 2']);
  });

  it('opens a bill from its title', () => {
    const onSelect = vi.fn();
    render(<Harness onSelect={onSelect} />);
    fireEvent.click(screen.getByRole('button', { name: 'Bill 1' }));
    expect(onSelect).toHaveBeenCalledWith(1);
  });

  it('never rotates by itself under reduced motion', () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }));
    render(<Harness />);
    expect(screen.queryByTestId('hero-countdown')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Next bill' }));
    expect(shown()).toEqual(['Bill 2']);
  });

  it('drops the controls for a single bill', () => {
    render(<Harness bills={[bill(1)]} />);
    expect(screen.queryByRole('button', { name: 'Next bill' })).not.toBeInTheDocument();
    expect(screen.queryByTestId('hero-countdown')).not.toBeInTheDocument();
  });
});
