import type { ParliamentBill, ParliamentBillStage, ParliamentDivision } from '../types/parliament';

export type PassageStageState = 'done' | 'current' | 'upcoming' | 'not-applicable';

export interface PassageStage {
  label: string;
  state: PassageStageState;
}

export interface BillPassage {
  origin: 'Commons' | 'Lords';
  other: 'Commons' | 'Lords';
  originStages: PassageStage[];
  otherStages: PassageStage[];
  amendmentStages: PassageStage[];
  royalAssent: PassageStage;
}

const PROCEDURAL = /programme motion|money resolution|ways and means|carry-over|allocation of time|committal/i;
const AMENDMENT = /consideration of|ping-pong|lords message|commons amendments|lords amendments/i;

export function houseName(value: string | null | undefined): 'Commons' | 'Lords' | null {
  if (value === 'Commons' || value === 'Lords') return value;
  return null;
}

export function isRoyalAssent(stageName: string | null | undefined): boolean {
  return (stageName ?? '').toLowerCase().includes('royal assent');
}

export function isAmendmentStage(stageName: string | null | undefined): boolean {
  return AMENDMENT.test(stageName ?? '');
}

export function isProceduralStage(stageName: string | null | undefined): boolean {
  return PROCEDURAL.test(stageName ?? '');
}

function todayIso(now: Date): string {
  return now.toISOString().slice(0, 10);
}

function pastSittings(stage: ParliamentBillStage, today: string): string[] {
  return (stage.sittings ?? []).filter(date => date.slice(0, 10) <= today);
}

function stageCompleted(
  stages: ParliamentBillStage[],
  index: number,
  bill: ParliamentBill,
  today: string,
): boolean {
  const stage = stages[index];
  if (pastSittings(stage, today).length > 0) return true;
  if (isRoyalAssent(stage.stage_name) && bill.is_act) return true;
  return stages.slice(index + 1).some(later => pastSittings(later, today).length > 0 || (isRoyalAssent(later.stage_name) && bill.is_act));
}

export function stageState(
  stages: ParliamentBillStage[],
  index: number,
  bill: ParliamentBill,
  now: Date = new Date(),
): PassageStageState {
  const today = todayIso(now);
  if (stageCompleted(stages, index, bill, today)) return 'done';
  const firstOpen = stages.findIndex((_, i) => !stageCompleted(stages, i, bill, today));
  return index === firstOpen ? 'current' : 'upcoming';
}

export function displayStageLabel(stage: ParliamentBillStage, bill: ParliamentBill, state: PassageStageState): string {
  if (isRoyalAssent(stage.stage_name) && state !== 'done' && !bill.is_act) {
    return 'Awaiting Royal Assent';
  }
  return stage.stage_name ?? 'Stage';
}

export function billStageLabel(bill: ParliamentBill): string {
  if (bill.passed_under_parliament_acts) return 'Passed under the Parliament Acts';
  if (bill.is_act) return 'Royal Assent';
  if (bill.is_defeated) return 'Defeated';
  if (bill.bill_withdrawn) return 'Withdrawn';
  if (isRoyalAssent(bill.current_stage_name)) return 'Awaiting Royal Assent';
  return bill.current_stage_name ?? 'Active';
}

export function billHouseLabel(bill: ParliamentBill): string {
  const stage = (bill.current_stage_name ?? '').toLowerCase();
  if (stage.includes('ping-pong') || stage.includes('consideration of')) return 'Both Houses';
  if (isRoyalAssent(bill.current_stage_name) || bill.current_house === 'Unassigned') return 'Both Houses';
  if (bill.current_house === 'Commons' || bill.current_house === 'Lords') return bill.current_house;
  return bill.current_house ?? '—';
}

function panelStages(
  stages: ParliamentBillStage[],
  bill: ParliamentBill,
  house: 'Commons' | 'Lords',
  now: Date,
): PassageStage[] {
  return stages
    .map((stage, index) => ({ stage, index }))
    .filter(({ stage }) => houseName(stage.house) === house && !isRoyalAssent(stage.stage_name) && !isAmendmentStage(stage.stage_name))
    .map(({ stage, index }) => {
      const state = stageState(stages, index, bill, now);
      return { label: displayStageLabel(stage, bill, state), state };
    });
}

export function buildBillPassage(
  bill: ParliamentBill,
  stages: ParliamentBillStage[],
  now: Date = new Date(),
): BillPassage {
  const ordered = [...stages].sort((a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0));
  const origin: 'Commons' | 'Lords' = bill.originating_house === 'Lords' ? 'Lords' : 'Commons';
  const other: 'Commons' | 'Lords' = origin === 'Commons' ? 'Lords' : 'Commons';

  const amendmentStages = ordered
    .map((stage, index) => ({ stage, index }))
    .filter(({ stage }) => isAmendmentStage(stage.stage_name))
    .map(({ stage, index }) => {
      const state = stageState(ordered, index, bill, now);
      return { label: displayStageLabel(stage, bill, state), state };
    });

  const royalIndex = ordered.findIndex(stage => isRoyalAssent(stage.stage_name));
  let royalAssent: PassageStage;
  if (royalIndex === -1) {
    royalAssent = {
      label: bill.is_act ? 'Royal Assent' : 'Awaiting Royal Assent',
      state: bill.is_act ? 'done' : 'upcoming',
    };
  } else {
    const state = stageState(ordered, royalIndex, bill, now);
    royalAssent = { label: displayStageLabel(ordered[royalIndex], bill, state), state };
  }

  return {
    origin,
    other,
    originStages: panelStages(ordered, bill, origin, now),
    otherStages: panelStages(ordered, bill, other, now),
    amendmentStages: amendmentStages.length > 0
      ? amendmentStages
      : [{ label: 'Consideration of amendments', state: royalAssent.state === 'done' ? 'done' : 'upcoming' }],
    royalAssent,
  };
}

export function divisionSummary(stage: ParliamentBillStage): string | null {
  if (stage.divisions?.length) {
    return stage.divisions.map(formatDivision).join(' · ');
  }
  if (stage.agreed_without_vote || stage.division_outcome === 'no_division') {
    return 'Agreed without a vote';
  }
  if (!stage.sittings?.length) return null;
  if (stage.division_outcome == null) return 'Division result not yet recorded';
  return null;
}

function formatDivision(division: ParliamentDivision): string {
  if (division.house === 'Lords' || division.content_count != null || division.not_content_count != null) {
    const result = division.did_pass == null ? '' : division.did_pass ? ' — agreed' : ' — negatived';
    return `Division — ${division.content_count ?? 0} Contents · ${division.not_content_count ?? 0} Not contents${result}`;
  }
  const result = division.did_pass == null ? '' : division.did_pass ? ' — agreed' : ' — negatived';
  return `Division — ${division.aye_count ?? 0} Ayes · ${division.no_count ?? 0} Noes${result}`;
}

export function latestSitting(stage: ParliamentBillStage): string | null {
  const dates = [...(stage.sittings ?? [])].sort();
  return dates.length ? dates[dates.length - 1] : null;
}
