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

/** The main stages bills.parliament.uk always shows for each House, including
 *  stages the bill has not reached yet. */
export const MAIN_HOUSE_STAGES = [
  '1st reading',
  '2nd reading',
  'Committee stage',
  'Report stage',
  '3rd reading',
] as const;

export function mainStageKey(stageName: string | null | undefined): (typeof MAIN_HOUSE_STAGES)[number] | null {
  const name = (stageName ?? '').toLowerCase().replace(/\s+/g, ' ').trim();
  if (!name) return null;
  if (name.includes('1st reading') || name.includes('first reading')) return '1st reading';
  if (name.includes('2nd reading') || name.includes('second reading')) return '2nd reading';
  if (name.includes('3rd reading') || name.includes('third reading')) return '3rd reading';
  // "Committal (to a Select Committee)" is procedural, not the Committee stage.
  if (name.includes('committal')) return null;
  if (name.includes('committee')) return 'Committee stage';
  if (name.includes('report')) return 'Report stage';
  return null;
}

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

function recordedMainStage(
  stages: ParliamentBillStage[],
  house: 'Commons' | 'Lords',
  label: (typeof MAIN_HOUSE_STAGES)[number],
): { stage: ParliamentBillStage; index: number } | null {
  const index = stages.findIndex(stage => houseName(stage.house) === house && mainStageKey(stage.stage_name) === label);
  if (index === -1) return null;
  return { stage: stages[index], index };
}

function markPassageStates(done: boolean[]): PassageStageState[] {
  if (done.every(Boolean)) return done.map(() => 'done');
  const current = done.findIndex(value => !value);
  return done.map((value, index) => (value ? 'done' : index === current ? 'current' : 'upcoming'));
}

function houseStageDone(
  stages: ParliamentBillStage[],
  bill: ParliamentBill,
  house: 'Commons' | 'Lords',
  label: (typeof MAIN_HOUSE_STAGES)[number],
  today: string,
): boolean {
  if (bill.is_act) return true;
  const recorded = recordedMainStage(stages, house, label);
  if (recorded && stageCompleted(stages, recorded.index, bill, today)) return true;
  // A later main stage in the same House means this one is finished, even if
  // the earlier stage row has not been written yet.
  const later = MAIN_HOUSE_STAGES.slice(MAIN_HOUSE_STAGES.indexOf(label) + 1);
  return later.some(next => {
    const nextRecorded = recordedMainStage(stages, house, next);
    return nextRecorded != null && stageCompleted(stages, nextRecorded.index, bill, today);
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
  const today = todayIso(now);

  const originDone = MAIN_HOUSE_STAGES.map(label => houseStageDone(ordered, bill, origin, label, today));
  const otherDone = MAIN_HOUSE_STAGES.map(label => houseStageDone(ordered, bill, other, label, today));

  const amendmentRecords = ordered
    .map((stage, index) => ({ stage, index }))
    .filter(({ stage }) => isAmendmentStage(stage.stage_name));
  const royalIndex = ordered.findIndex(stage => isRoyalAssent(stage.stage_name));
  const housesDone = originDone.every(Boolean) && otherDone.every(Boolean);
  const amendmentsDone = bill.is_act
    || (royalIndex !== -1 && stageCompleted(ordered, royalIndex, bill, today))
    || (amendmentRecords.length > 0 && amendmentRecords.every(({ index }) => stageCompleted(ordered, index, bill, today)) && isRoyalAssent(bill.current_stage_name));
  const royalDone = bill.is_act || (royalIndex !== -1 && stageCompleted(ordered, royalIndex, bill, today));

  const sequenceDone = [...originDone, ...otherDone, housesDone && amendmentsDone, royalDone];
  // Consideration of amendments stays upcoming until both Houses have finished
  // their main stages, even if an amendment row has not been created yet.
  if (!housesDone) sequenceDone[sequenceDone.length - 2] = false;
  const sequenceStates = markPassageStates(sequenceDone);

  const originStates = sequenceStates.slice(0, MAIN_HOUSE_STAGES.length);
  const otherStates = sequenceStates.slice(MAIN_HOUSE_STAGES.length, MAIN_HOUSE_STAGES.length * 2);
  const amendmentState = sequenceStates[sequenceStates.length - 2];
  const royalState = sequenceStates[sequenceStates.length - 1];

  const royalAssent: PassageStage = {
    label: royalState === 'done' || bill.is_act ? 'Royal Assent' : 'Awaiting Royal Assent',
    state: royalState,
  };

  return {
    origin,
    other,
    originStages: MAIN_HOUSE_STAGES.map((label, index) => ({ label, state: originStates[index] })),
    otherStages: MAIN_HOUSE_STAGES.map((label, index) => ({ label, state: otherStates[index] })),
    amendmentStages: [{ label: 'Consideration of amendments', state: amendmentState }],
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
