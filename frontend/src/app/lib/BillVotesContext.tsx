'use client';

import { createContext, useCallback, useContext, useMemo, useState } from 'react';

export type VoteChoice = 'for' | 'against';

interface BillVotesValue {
  votedMap: Record<number, VoteChoice>;
  castVote: (id: number, choice: VoteChoice) => void;
}

const BillVotesContext = createContext<BillVotesValue | null>(null);

function useVoteState(): BillVotesValue {
  const [votedMap, setVotedMap] = useState<Record<number, VoteChoice>>({});
  const castVote = useCallback(
    (id: number, choice: VoteChoice) => setVotedMap(prev => ({ ...prev, [id]: choice })),
    [],
  );
  return useMemo(() => ({ votedMap, castVote }), [votedMap, castVote]);
}

/** Shares the visitor's own bill votes between the hero and the Bill Board, so
 *  a vote cast in one is already recorded in the other. */
export function BillVotesProvider({ children }: { children: React.ReactNode }) {
  return <BillVotesContext value={useVoteState()}>{children}</BillVotesContext>;
}

/** Falls back to state local to the caller when rendered outside a provider. */
export function useBillVotes(): BillVotesValue {
  const shared = useContext(BillVotesContext);
  const local = useVoteState();
  return shared ?? local;
}
