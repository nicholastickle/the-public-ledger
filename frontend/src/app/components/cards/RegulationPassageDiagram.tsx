import type { ParliamentRegulation } from '../../types/parliament';
import { buildRegulationPassage } from '../../lib/regulationPassage';
import { PassagePanel } from './PassagePanel';

interface Props {
  regulation: ParliamentRegulation;
}

/** Instrument passage from the stored procedure, laying dates, sifting,
 *  prayer status, and outcome — not from generated demo steps. */
export default function RegulationPassageDiagram({ regulation }: Props) {
  const panels = buildRegulationPassage(regulation);

  return (
    <div className="passage-diagram" style={{ gridTemplateColumns: `repeat(${panels.length}, minmax(0, 1fr))` }}>
      {panels.map(panel => (
        <PassagePanel key={panel.heading} heading={panel.heading} house={panel.house} stages={panel.stages} />
      ))}
    </div>
  );
}
