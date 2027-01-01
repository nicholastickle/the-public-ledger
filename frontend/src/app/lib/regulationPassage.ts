import type { ParliamentRegulation } from '../types/parliament';
import type { PassageStage, PassageStageState } from './billPassage';

export interface RegulationPassagePanel {
  heading: string;
  house: 'Commons' | 'Lords' | 'Made';
  stages: PassageStage[];
}

export interface RegulationHistoryEntry {
  id: string;
  stepName: string;
  house: 'Commons' | 'Lords' | 'Made' | null;
  date: string | null;
  detail: string | null;
}

function houses(reg: ParliamentRegulation): ('Commons' | 'Lords')[] {
  if (reg.house === 'Commons') return ['Commons'];
  if (reg.house === 'Lords') return ['Lords'];
  return ['Commons', 'Lords'];
}

function settled(reg: ParliamentRegulation): boolean {
  return reg.status !== 'pending' || (reg.outcome != null && reg.outcome !== 'pending');
}

function outcomeLabel(reg: ParliamentRegulation): string {
  const outcome = reg.outcome ?? reg.status;
  if (outcome === 'approved') return 'Approved';
  if (outcome === 'annulled') return 'Annulled';
  if (outcome === 'withdrawn') return 'Withdrawn';
  if (outcome === 'revoked') return 'Revoked';
  if (outcome === 'not_approved') return 'Not approved';
  if (outcome === 'lapsed') return 'Lapsed';
  if (outcome === 'made' || reg.status === 'made') return 'Remains law';
  return 'Outcome';
}

function prayerState(reg: ParliamentRegulation): PassageStageState {
  if (!reg.prayer_status) return settled(reg) ? 'not-applicable' : 'upcoming';
  if (reg.prayer_status === 'tabled' && !settled(reg)) return 'current';
  return 'done';
}

export function buildRegulationPassage(reg: ParliamentRegulation): RegulationPassagePanel[] {
  const laid = houses(reg);
  const affirmative = reg.procedure === 'affirmative' || reg.procedure === 'super-affirmative';
  const panels: RegulationPassagePanel[] = [];

  if (reg.sifting_result) {
    panels.push({
      heading: 'Sifting',
      house: 'Made',
      stages: [
        {
          label: reg.sifting_result === 'affirmative_recommended'
            ? 'Recommended for the affirmative procedure'
            : reg.sifting_result === 'negative_agreed'
              ? 'Negative procedure agreed'
              : 'Sifting in progress',
          state: reg.sifting_result === 'pending' ? 'current' : 'done',
        },
        ...(reg.followed_by_instrument_id
          ? [{ label: `Re-laid as ${reg.followed_by_instrument_id}`, state: 'done' as const }]
          : []),
      ],
    });
  }

  if (affirmative) {
    for (const house of laid) {
      panels.push({
        heading: `Before the House of ${house}`,
        house,
        stages: [
          { label: 'Laid before the House', state: reg.laid_date ? 'done' : 'upcoming' },
          {
            label: 'Approval',
            state: settled(reg) ? 'done' : reg.laid_date ? 'current' : 'upcoming',
          },
        ],
      });
    }
  } else {
    for (const house of laid) {
      panels.push({
        heading: `Before the House of ${house}`,
        house,
        stages: [
          { label: 'Laid before the House', state: reg.laid_date ? 'done' : 'upcoming' },
          { label: prayerLabel(reg), state: prayerState(reg) },
        ],
      });
    }
  }

  const outcome = reg.outcome ?? reg.status;
  const outcomeDone = settled(reg);
  panels.push({
    heading: 'Outcome',
    house: 'Made',
    stages: [
      {
        label: outcomeDone ? outcomeLabel(reg) : 'Awaiting outcome',
        state: outcomeDone ? 'done' : 'current',
      },
      {
        label: 'Comes into force',
        state: reg.came_into_force ? 'done' : outcomeDone && outcome !== 'withdrawn' && outcome !== 'annulled' && outcome !== 'not_approved' && outcome !== 'lapsed' ? 'current' : 'upcoming',
      },
    ],
  });

  return panels;
}

function prayerLabel(reg: ParliamentRegulation): string {
  if (reg.prayer_status === 'tabled') return 'Prayer motion tabled';
  if (reg.prayer_status === 'debated') return 'Prayer motion debated';
  if (reg.prayer_status === 'rejected') return 'Prayer motion rejected';
  if (reg.prayer_status === 'succeeded') return 'Prayer motion carried';
  if (reg.prayer_status === 'withdrawn') return 'Prayer motion withdrawn';
  return 'Prayer motion';
}

export function buildRegulationHistory(reg: ParliamentRegulation): RegulationHistoryEntry[] {
  const entries: RegulationHistoryEntry[] = [];
  if (reg.laid_date) {
    for (const house of houses(reg)) {
      entries.push({
        id: `${reg.id}-laid-${house}`,
        stepName: `Laid before the House of ${house}`,
        house,
        date: reg.laid_date,
        detail: null,
      });
    }
  }
  if (reg.sifting_result) {
    entries.push({
      id: `${reg.id}-sifting`,
      stepName: reg.sifting_result === 'affirmative_recommended'
        ? 'Sifting recommended the affirmative procedure'
        : reg.sifting_result === 'negative_agreed'
          ? 'Sifting agreed the negative procedure'
          : 'Sifting in progress',
      house: null,
      date: reg.sifting_deadline ?? null,
      detail: reg.followed_by_instrument_id ? `Re-laid as ${reg.followed_by_instrument_id}` : null,
    });
  }
  if (reg.prayer_status) {
    entries.push({
      id: `${reg.id}-prayer`,
      stepName: prayerLabel(reg),
      house: null,
      date: reg.outcome_date ?? null,
      detail: null,
    });
  }
  if (reg.made_date) {
    entries.push({
      id: `${reg.id}-made`,
      stepName: 'Instrument made',
      house: 'Made',
      date: reg.made_date,
      detail: null,
    });
  }
  if (settled(reg)) {
    entries.push({
      id: `${reg.id}-outcome`,
      stepName: outcomeLabel(reg),
      house: 'Made',
      date: reg.outcome_date ?? reg.made_date,
      detail: reg.came_into_force ? 'Came into force' : null,
    });
  }
  return entries.reverse();
}
