import { describe, expect, it } from 'vitest';
import { buildBillPassage } from '@/app/lib/billPassage';
import type { ParliamentBill, ParliamentBillStage } from '@/app/types/parliament';
import bill4035 from '../fixtures/bill-4035.json';
import stages4035 from '../fixtures/stages-4035.json';

describe('passage views no longer invent skipped stages', () => {
  it('does not mark the Lords Report stage of bill 4035 as skipped', () => {
    const passage = buildBillPassage(bill4035 as ParliamentBill, stages4035 as ParliamentBillStage[], new Date('2027-01-01'));
    const report = passage.otherStages.find(stage => stage.label === 'Report stage');
    expect(report?.state).toBe('done');
  });
});
