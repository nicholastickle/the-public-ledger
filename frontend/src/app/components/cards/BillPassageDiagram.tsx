import type { ParliamentBill, ParliamentBillStage } from '../../types/parliament';
import { buildBillPassage } from '../../lib/billPassage';
import { PassagePanel } from './PassagePanel';

interface Props {
  bill: ParliamentBill;
  stages: ParliamentBillStage[];
}

/** The bill's passage from the stages API: origin House, other House,
 *  amendment rounds, and Royal Assent. */
export default function BillPassageDiagram({ bill, stages }: Props) {
  const passage = buildBillPassage(bill, stages);
  const columns = passage.amendmentStages.length > 0 ? 4 : 3;

  return (
    <div className="passage-diagram" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
      <PassagePanel heading={`Bill started in the House of ${passage.origin}`} house={passage.origin} stages={passage.originStages} />
      <PassagePanel heading={`Bill in the House of ${passage.other}`} house={passage.other} stages={passage.otherStages} />
      <PassagePanel heading="Consideration of amendments" house="Both Houses" stages={passage.amendmentStages} />
      <PassagePanel heading="Final stages" house="Royal Assent" stages={[passage.royalAssent]} />
    </div>
  );
}
