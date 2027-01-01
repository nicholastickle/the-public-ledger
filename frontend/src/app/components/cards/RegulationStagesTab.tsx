import type { ParliamentRegulation } from '../../types/parliament';
import { buildRegulationHistory } from '../../lib/regulationPassage';
import { generateAiVerdicts, aiAggregate } from '../../lib/mockVotes';
import { formatBillDate } from '../../lib/utils';
import HouseBadge from '../ui/HouseBadge';

interface Props {
  regulation: ParliamentRegulation;
}

/** Recorded instrument steps from the regulation's own fields. */
export default function RegulationStagesTab({ regulation }: Props) {
  const history = buildRegulationHistory(regulation);

  if (history.length === 0) {
    return <p className="stages-tab__division font-mono">No parliamentary steps recorded yet.</p>;
  }

  return (
    <ol className="stages-tab">
      {history.map(step => {
        const opinions = generateAiVerdicts(regulation.title, `${regulation.id}:${step.id}`);
        const agg = aiAggregate(opinions);
        return (
          <li key={step.id} className="stages-tab__entry">
            <div className="stages-tab__badge">
              <HouseBadge house={step.house ?? 'Made'} size={30} />
            </div>
            <div className="stages-tab__body">
              <div className="stages-tab__row">
                <span className="stages-tab__name">{step.stepName}</span>
                <span className="stages-tab__date font-mono">{step.date ? formatBillDate(step.date) : 'Date not recorded'}</span>
              </div>
              {step.detail && <p className="stages-tab__division font-mono">{step.detail}</p>}
              <p className="stages-tab__ai">
                AI panel at this step: {agg.approve} approve · {agg.reject} reject — &ldquo;{opinions[0].summary}&rdquo;
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
