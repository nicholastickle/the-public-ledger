import type { ParliamentBill, ParliamentBillStage } from '../../types/parliament';
import { divisionSummary, latestSitting } from '../../lib/billPassage';
import { generateAiVerdicts, aiAggregate } from '../../lib/mockVotes';
import { billDisplayTitle, formatBillDate } from '../../lib/utils';
import HouseBadge from '../ui/HouseBadge';

interface Props {
  bill: ParliamentBill;
  stages: ParliamentBillStage[];
}

function badgeHouse(stage: ParliamentBillStage): string {
  if ((stage.stage_name ?? '').toLowerCase().includes('royal assent')) return 'Royal Assent';
  if (stage.house === 'Commons' || stage.house === 'Lords') return stage.house;
  return 'Royal Assent';
}

/** Every stage the bill has reached, most recent first, from the stages API. */
export default function BillStagesTab({ bill, stages }: Props) {
  const title = billDisplayTitle(bill);
  const history = [...stages].sort((a, b) => (b.sort_order ?? 0) - (a.sort_order ?? 0));

  if (history.length === 0) {
    return <p className="stages-tab__division font-mono">No stages recorded yet.</p>;
  }

  return (
    <ol className="stages-tab">
      {history.map(stage => {
        const opinions = generateAiVerdicts(title, `${bill.id}:${stage.id}`);
        const agg = aiAggregate(opinions);
        const date = latestSitting(stage);
        const division = divisionSummary(stage);
        return (
          <li key={stage.id} className="stages-tab__entry">
            <div className="stages-tab__badge">
              <HouseBadge house={badgeHouse(stage)} size={30} />
            </div>
            <div className="stages-tab__body">
              <div className="stages-tab__row">
                <span className="stages-tab__name">
                  {(stage.stage_name ?? '').toLowerCase().includes('royal assent') && !bill.is_act && !(stage.sittings ?? []).length
                    ? 'Awaiting Royal Assent'
                    : stage.stage_name}
                </span>
                <span className="stages-tab__date font-mono">{date ? formatBillDate(date) : 'No sitting date'}</span>
              </div>
              {division && <p className="stages-tab__division font-mono">{division}</p>}
              <p className="stages-tab__ai">
                AI panel at this stage: {agg.approve} approve · {agg.reject} reject — &ldquo;{opinions[0].summary}&rdquo;
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
