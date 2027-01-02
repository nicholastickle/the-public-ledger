import type { ParliamentBill, ParliamentBillStage } from '../../types/parliament';
import { buildBillPassage } from '../../lib/billPassage';
import { PassagePanel } from './PassagePanel';

interface Props {
  bill: ParliamentBill;
  stages: ParliamentBillStage[];
}

/** The bill's passage in the same main-stage outline as bills.parliament.uk:
 *  both Houses, then Consideration of amendments and Royal Assent. */
export default function BillPassageDiagram({ bill, stages }: Props) {
  const passage = buildBillPassage(bill, stages);

  return (
    <div className="passage-diagram" style={{ gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
      <PassagePanel heading={`Bill started in the House of ${passage.origin}`} house={passage.origin} stages={passage.originStages} />
      <PassagePanel heading={`Bill in the House of ${passage.other}`} house={passage.other} stages={passage.otherStages} />
      <PassagePanel heading="Final stages" house="Royal Assent" stages={[...passage.amendmentStages, passage.royalAssent]} />
    </div>
  );
}
