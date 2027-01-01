import { describe, expect, it } from 'vitest';
import type { ParliamentBill, ParliamentBillStage } from '@/app/types/parliament';
import {
  billHouseLabel,
  billStageLabel,
  buildBillPassage,
  divisionSummary,
  stageState,
} from '@/app/lib/billPassage';
import bill4035 from '../fixtures/bill-4035.json';
import stages4035 from '../fixtures/stages-4035.json';
import bill4129 from '../fixtures/bill-4129.json';
import stages4129 from '../fixtures/stages-4129.json';
import bill4065 from '../fixtures/bill-4065.json';
import stages4065 from '../fixtures/stages-4065.json';

const NOW = new Date('2027-01-01T12:00:00Z');

describe('bill passage from real stages', () => {
  it('marks bill 4035 through ping-pong as done and Royal Assent as awaiting', () => {
    const bill = bill4035 as ParliamentBill;
    const stages = stages4035 as ParliamentBillStage[];
    const passage = buildBillPassage(bill, stages, NOW);

    expect(passage.origin).toBe('Commons');
    expect(passage.originStages.every(stage => stage.state === 'done')).toBe(true);
    expect(passage.otherStages.find(stage => stage.label === '1st reading')?.state).toBe('done');
    expect(passage.otherStages.find(stage => stage.label === '3rd reading')?.state).toBe('done');
    expect(passage.otherStages.find(stage => stage.label === 'Report stage')?.state).toBe('done');
    expect(passage.amendmentStages.map(stage => stage.label)).toEqual([
      'Consideration of Lords amendments',
      'Consideration of Commons amendments and / or reasons',
      'Consideration of Lords message',
    ]);
    expect(passage.amendmentStages.every(stage => stage.state === 'done')).toBe(true);
    expect(passage.royalAssent).toEqual({ label: 'Awaiting Royal Assent', state: 'current' });
    expect(billStageLabel(bill)).toBe('Awaiting Royal Assent');
    expect(billHouseLabel(bill)).toBe('Both Houses');
  });

  it('starts a Lords-first bill in the Lords and treats a stage with no sitting as current', () => {
    const bill = bill4129 as ParliamentBill;
    const stages = stages4129 as ParliamentBillStage[];
    const passage = buildBillPassage(bill, stages, NOW);

    expect(passage.origin).toBe('Lords');
    expect(passage.other).toBe('Commons');
    expect(passage.originStages.every(stage => stage.state === 'done')).toBe(true);
    expect(passage.otherStages.find(stage => stage.label === 'Committee stage')?.state).toBe('done');
    expect(passage.otherStages.find(stage => stage.label === 'Report stage')?.state).toBe('current');
    expect(passage.royalAssent.state).toBe('upcoming');
  });

  it('shows agreed without a vote and a recorded division from the 4035 stages', () => {
    const stages = stages4035 as ParliamentBillStage[];
    const secondReading = stages.find(stage => stage.stage_name === '2nd reading' && stage.house === 'Commons')!;
    const report = stages.find(stage => stage.stage_name === 'Report stage' && stage.house === 'Commons')!;
    expect(divisionSummary(secondReading)).toBe('Agreed without a vote');
    expect(divisionSummary(report)).toMatch(/Division — 151 Ayes · 258 Noes/);
  });

  it('marks every stage of an Act, including Royal Assent, as done', () => {
    const bill = bill4065 as ParliamentBill;
    const stages = stages4065 as ParliamentBillStage[];
    const passage = buildBillPassage(bill, stages, NOW);
    expect(bill.is_act).toBe(true);
    expect(passage.royalAssent).toEqual({ label: 'Royal Assent', state: 'done' });
    expect(stages.every((_, index) => stageState(stages, index, bill, NOW) === 'done')).toBe(true);
    expect(billStageLabel(bill)).toBe('Royal Assent');
  });
});
