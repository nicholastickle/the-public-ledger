import type { ParliamentBill } from '../../types/parliament';
import { billHouse, billStatus, stageLabel, isVoteOpen, billGovVote, billAiTally, type BillVotes } from '../board/DepartureBoardSection';
import { billDisplayTitle } from '../../lib/utils';
import VoteTallyTable from '../board/VoteTallyTable';
import BookmarkButton from './BookmarkButton';
import HouseBadge from '../ui/HouseBadge';
import { StageIcon, NumberIcon, HouseIcon } from './CardMetaIcons';

interface Props {
  bill: ParliamentBill;
  votes?: BillVotes;
  myVote?: 'for' | 'against';
  onSelect: () => void;
  onVote: (choice: 'for' | 'against') => void;
}

/** BillRow reshaped into a card for phones, where the table's own column fold
 *  leaves the header a full scroll away from anything past the first couple of
 *  rows. Tapping anywhere on the card opens the same detail modal as the row;
 *  VoteTallyTable already keeps its own clicks from bubbling into that — it is
 *  the same vote-tally table the detail modal uses, just narrower. */
export default function BillCard({ bill, votes, myVote, onSelect, onVote }: Props) {
  const vOpen = isVoteOpen(bill);
  const title = billDisplayTitle(bill);
  const status = billStatus(bill);

  return (
    <article className="ledger-card" onClick={onSelect}>
      <div className="flex items-center gap-xs">
        <HouseBadge house={bill.originating_house} size={22} />
        <button type="button" className="ledger-table__title" onClick={onSelect}>
          {title}
        </button>
      </div>

      <div className="ledger-card__vote">
        <VoteTallyTable
          title={title}
          context="bill"
          forLabel="Aye"
          againstLabel="No"
          forTallyLabel="Ayes"
          againstTallyLabel="Noes"
          isOpen={vOpen}
          myVote={myVote ?? null}
          onVote={onVote}
          publicVote={{ for: votes?.shadowAyes ?? 0, against: votes?.shadowNoes ?? 0 }}
          ai={billAiTally(bill)}
          gov={billGovVote(bill)}
          forceRevealed
        />
      </div>

      <div className="ledger-card__footer">
        <div className="ledger-card__footer-items">
          {/* The bill's raw current stage, exactly as Parliament names it. */}
          <span className="ledger-card__footer-item" style={{ color: status.color }}>
            <StageIcon />
            {stageLabel(bill)}
          </span>
          <span className="ledger-card__footer-item font-mono tabular-nums">
            <NumberIcon />
            No. {bill.id}
          </span>
          <span className="ledger-card__footer-item">
            <HouseIcon />
            {billHouse(bill)}
          </span>
        </div>

        <BookmarkButton title={title} />
      </div>
    </article>
  );
}
