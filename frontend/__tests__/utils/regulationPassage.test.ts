import { describe, expect, it } from 'vitest';
import type { ParliamentRegulation } from '@/app/types/parliament';
import { buildRegulationHistory, buildRegulationPassage } from '@/app/lib/regulationPassage';
import approved from '../fixtures/reg-8rEjyTUy.json';
import withdrawn from '../fixtures/reg-bf1QM6In.json';
import rejectedPrayer from '../fixtures/reg-meOzHTQS.json';
import tabledPrayer from '../fixtures/reg-z5Gku103.json';

function outcomeFixture(overrides: Partial<ParliamentRegulation>): ParliamentRegulation {
  return {
    id: 'fixture',
    title: 'Fixture instrument',
    enabling_act: 'Test Act',
    procedure: 'negative',
    laid_date: '2026-06-01',
    made_date: '2026-06-01',
    deadline: null,
    status: 'made',
    house: 'Both',
    last_update: '2026-06-01T00:00:00Z',
    detail_url: null,
    paper_number: null,
    ...overrides,
  };
}

describe('regulation passage from stored outcomes', () => {
  it('shows a tabled prayer on a pending instrument', () => {
    const reg = tabledPrayer as ParliamentRegulation;
    const passage = buildRegulationPassage(reg);
    expect(passage.some(panel => panel.stages.some(stage => stage.label === 'Approval' && stage.state === 'current'))).toBe(true);
    expect(buildRegulationHistory(reg).some(step => step.stepName === 'Prayer motion tabled')).toBe(true);
  });

  it('shows an approved instrument and a rejected prayer', () => {
    const approvedReg = approved as ParliamentRegulation;
    expect(buildRegulationHistory(approvedReg).some(step => step.stepName === 'Approved')).toBe(true);

    const rejected = rejectedPrayer as ParliamentRegulation;
    expect(buildRegulationHistory(rejected).some(step => step.stepName === 'Prayer motion rejected')).toBe(true);
  });

  it('shows a withdrawn instrument', () => {
    const reg = withdrawn as ParliamentRegulation;
    expect(buildRegulationPassage(reg).at(-1)?.stages[0]).toEqual({ label: 'Withdrawn', state: 'done' });
  });

  it.each([
    ['annulled', 'Annulled'],
    ['revoked', 'Revoked'],
    ['lapsed', 'Lapsed'],
    ['not_approved', 'Not approved'],
    ['made', 'Remains law'],
  ] as const)('records the %s outcome', (outcome, label) => {
    const reg = outcomeFixture({ outcome, status: outcome === 'made' ? 'made' : outcome, came_into_force: outcome === 'made' });
    expect(buildRegulationPassage(reg).at(-1)?.stages[0].label).toBe(label);
  });
});
