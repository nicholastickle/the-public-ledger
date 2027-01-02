import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { BillVotesProvider, useBillVotes } from '@/app/lib/BillVotesContext';

function Voter({ name }: { name: string }) {
  const { votedMap, castVote } = useBillVotes();
  return <button onClick={() => castVote(7, 'for')}>{name}: {votedMap[7] ?? 'none'}</button>;
}

describe('BillVotesContext', () => {
  it('shares a vote between everything inside the provider', () => {
    render(<BillVotesProvider><Voter name="hero" /><Voter name="board" /></BillVotesProvider>);
    fireEvent.click(screen.getByText('hero: none'));
    expect(screen.getByText('board: for')).toBeInTheDocument();
  });

  it('keeps votes local without a provider', () => {
    render(<><Voter name="a" /><Voter name="b" /></>);
    fireEvent.click(screen.getByText('a: none'));
    expect(screen.getByText('a: for')).toBeInTheDocument();
    expect(screen.getByText('b: none')).toBeInTheDocument();
  });
});
