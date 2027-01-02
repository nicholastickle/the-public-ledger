import { render } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import HeroBot from '@/app/components/hero/HeroBot';

describe('HeroBot', () => {
  it('is decorative, so assistive tech skips it', () => {
    const { container } = render(<HeroBot />);
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
  });

  it('draws the eyes and hat as separate layers, so each can move', () => {
    const { container } = render(<HeroBot />);
    expect(container.querySelectorAll('.hero-bot__eyes .hero-bot__eye')).toHaveLength(2);
    expect(container.querySelector('.hero-bot__hat')).toBeInTheDocument();
  });

  it('gives each bot on the page its own clip path', () => {
    const { container } = render(<><HeroBot /><HeroBot /></>);
    const ids = [...container.querySelectorAll('clipPath')].map(c => c.id);
    expect(new Set(ids).size).toBe(2);
  });
});
