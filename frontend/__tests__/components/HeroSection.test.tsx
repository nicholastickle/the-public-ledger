import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, afterEach } from 'vitest';
import HeroSection from '@/app/components/hero/HeroSection';
import type { ParliamentBill, ParliamentRegulation } from '@/app/types/parliament';

const bill = (id: number): ParliamentBill => ({
  id, short_title: `Bill ${id}`, long_title: null, originating_house: 'Lords', current_house: 'Commons',
  current_stage_name: '2nd reading', is_act: false, is_defeated: false, bill_withdrawn: null,
  parliament_last_update: null, detail_url: null,
});
const regulation = (id: string, status: ParliamentRegulation['status']) => ({ id, status }) as ParliamentRegulation;

function setViewport(width: number, height: number) {
  Object.defineProperty(window, 'innerWidth', { value: width, writable: true, configurable: true });
  Object.defineProperty(window, 'innerHeight', { value: height, writable: true, configurable: true });
}

const ORIGINAL_WIDTH = window.innerWidth;
const ORIGINAL_HEIGHT = window.innerHeight;

afterEach(() => {
  setViewport(ORIGINAL_WIDTH, ORIGINAL_HEIGHT);
});

describe('HeroSection', () => {
  it('sizes the mobile hero with svh, not dvh', () => {
    // dvh tracks the browser chrome's live on-screen height, which changes as
    // the address bar hides/shows while scrolling — the hero would visibly
    // grow and shrink and shove every section below it up and down. svh is
    // locked to the smallest possible viewport, so it can't do that.
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    const section = container.querySelector('section')!;
    expect(section.className).toContain('min-h-svh');
    expect(section.className).not.toContain('min-h-dvh');
  });

  it('locks the mobile hero to the height measured on landing', () => {
    setViewport(375, 720);
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    const section = container.querySelector('section')! as HTMLElement;
    expect(section.style.minHeight).toBe('720px');
  });

  it('ignores a height-only resize, such as the toolbar showing or hiding', () => {
    setViewport(375, 720);
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    const section = container.querySelector('section')! as HTMLElement;

    // Same width, shorter height — the address bar reappearing, not a real resize.
    setViewport(375, 640);
    fireEvent.resize(window);

    expect(section.style.minHeight).toBe('720px');
  });

  it('re-measures on a genuine width change, such as device rotation', () => {
    setViewport(375, 720);
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    const section = container.querySelector('section')! as HTMLElement;

    setViewport(720, 375);
    fireEvent.resize(window);

    expect(section.style.minHeight).toBe('');
  });

  it('does not lock a fixed height at desktop widths', () => {
    setViewport(1280, 800);
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    const section = container.querySelector('section')! as HTMLElement;
    expect(section.style.minHeight).toBe('');
  });

  it('features the first five bills in the order the Bill Board lists them', () => {
    const { container } = render(<HeroSection bills={[9, 3, 7, 1, 8, 2].map(bill)} regulations={[]} />);
    const titles = [...container.querySelectorAll('.hero-slide')].map(s => s.getAttribute('aria-label'));
    expect(titles).toEqual(['Bill 1', 'Bill 2', 'Bill 3', 'Bill 7', 'Bill 8']);
  });

  it('quotes live counts, leaving out regulations already settled', () => {
    render(<HeroSection bills={[1, 2].map(bill)} regulations={[regulation('a', 'pending'), regulation('b', 'made')]} />);
    expect(screen.getByText('2 bills')).toBeInTheDocument();
    expect(screen.getByText('1 regulation')).toBeInTheDocument();
  });

  it('quotes no counts when showing demo data', () => {
    const { container } = render(<HeroSection bills={[]} regulations={[]} />);
    expect(container.querySelector('.hero-copy__lede')!.textContent).not.toMatch(/\d/);
  });

  it('takes Vote now to the current bill’s vote buttons', () => {
    render(<HeroSection bills={[bill(1)]} regulations={[]} />);
    fireEvent.click(screen.getByRole('button', { name: /vote now/i }));
    expect(screen.getByRole('button', { name: 'Vote Aye on Bill 1' })).toHaveFocus();
  });
});
