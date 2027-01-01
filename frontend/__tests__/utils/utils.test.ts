import { describe, it, expect } from 'vitest';
import { formatVotes, formatBillDate, formatDateNumeric, formatTimeAgo, formatCountdown, clipText, billSourceUrl, billPublicationsUrl, regulationYear, regulationSourceUrl, regulationMemorandumUrl, displayBillTitle, billTitleMatchesSearch } from '@/app/lib/utils';

describe('formatVotes', () => {
  it('shows the exact count with thousands separators, never abbreviated', () => {
    expect(formatVotes(1_000_000)).toBe('1,000,000');
    expect(formatVotes(2_400_000)).toBe('2,400,000');
    expect(formatVotes(100_000)).toBe('100,000');
    expect(formatVotes(18_400)).toBe('18,400');
    expect(formatVotes(1_000)).toBe('1,000');
  });

  it('never abbreviates to K or M', () => {
    for (const n of [1_000, 10_400, 50_000, 1_000_000]) {
      expect(formatVotes(n)).not.toMatch(/[KM]/);
    }
  });

  it('formats sub-thousand amounts as-is', () => {
    expect(formatVotes(500)).toBe('500');
    expect(formatVotes(0)).toBe('0');
  });
});

describe('formatBillDate', () => {
  it('formats a date in en-GB locale', () => {
    expect(formatBillDate('2025-03-18')).toBe('18 Mar 2025');
  });

  it('handles year boundaries correctly', () => {
    expect(formatBillDate('2026-01-01')).toBe('1 Jan 2026');
  });
});

describe('formatDateNumeric', () => {
  it('formats a date as zero-padded dd/mm/yyyy', () => {
    expect(formatDateNumeric('2026-08-04')).toBe('04/08/2026');
  });

  it('pads both the day and the month', () => {
    expect(formatDateNumeric('2026-01-09')).toBe('09/01/2026');
  });

  it('falls back to TBD for an unparseable date', () => {
    expect(formatDateNumeric('not-a-date')).toBe('TBD');
  });
});

describe('formatTimeAgo', () => {
  it('returns "just now" for timestamps under 1 minute ago', () => {
    const recent = new Date(Date.now() - 30_000).toISOString();
    expect(formatTimeAgo(recent)).toBe('just now');
  });

  it('returns minutes ago for timestamps within an hour', () => {
    const past = new Date(Date.now() - 5 * 60_000).toISOString();
    expect(formatTimeAgo(past)).toBe('5m ago');
  });

  it('returns hours ago for timestamps within a day', () => {
    const past = new Date(Date.now() - 2 * 3_600_000).toISOString();
    expect(formatTimeAgo(past)).toBe('2h ago');
  });

  it('returns days ago for older timestamps', () => {
    const past = new Date(Date.now() - 3 * 86_400_000).toISOString();
    expect(formatTimeAgo(past)).toBe('3d ago');
  });
});

describe('formatCountdown', () => {
  it('returns "closes TBD" when no date is given', () => {
    expect(formatCountdown(null, 'closed')).toBe('closes TBD');
    expect(formatCountdown(undefined, 'closed')).toBe('closes TBD');
  });

  it('returns the closedLabel when the date has already passed', () => {
    const past = new Date(Date.now() - 60_000).toISOString();
    expect(formatCountdown(past, 'vote closed')).toBe('vote closed');
  });

  it('returns a minute countdown for imminent deadlines', () => {
    // +2s buffer so a slow test runner can't shave the minute down by the
    // time formatCountdown re-reads Date.now() internally.
    const soon = new Date(Date.now() + 5 * 60_000 + 2_000).toISOString();
    expect(formatCountdown(soon, 'closed')).toBe('closes in 5m');
  });

  it('returns an hour countdown within the same day', () => {
    const soon = new Date(Date.now() + 3 * 3_600_000 + 2_000).toISOString();
    expect(formatCountdown(soon, 'closed')).toBe('closes in 3h');
  });

  it('returns a day/hour countdown under two weeks out', () => {
    const soon = new Date(Date.now() + 2 * 86_400_000 + 3_600_000 + 2_000).toISOString();
    expect(formatCountdown(soon, 'closed')).toBe('closes in 2d 1h');
  });

  it('returns a calendar date for deadlines two weeks or more away', () => {
    const future = new Date(Date.now() + 20 * 86_400_000);
    const expected = `closes ${future.getDate()} ${future.toLocaleString('en-GB', { month: 'short' })}`;
    expect(formatCountdown(future.toISOString(), 'closed')).toBe(expected);
  });
});

describe('clipText', () => {
  it('returns an em dash for null input', () => {
    expect(clipText(null, 10)).toBe('—');
  });

  it('returns the string unchanged when within the limit', () => {
    expect(clipText('Short title', 20)).toBe('Short title');
  });

  it('truncates with an ellipsis when over the limit', () => {
    expect(clipText('This is a much longer title than allowed', 12)).toBe('This is a m…');
  });
});

describe('billSourceUrl', () => {
  it('points at the bill\'s own record on Parliament\'s bills service', () => {
    expect(billSourceUrl(1234)).toBe('https://bills.parliament.uk/bills/1234');
  });
});

describe('billPublicationsUrl', () => {
  it('points at the bill\'s published documents', () => {
    expect(billPublicationsUrl(1234)).toBe('https://bills.parliament.uk/bills/1234/publications');
  });
});

describe('regulationYear', () => {
  it('prefers the date the instrument was laid', () => {
    expect(regulationYear({ laid_date: '2026-07-01', made_date: '2025-01-01', title: 'The X Regulations 2024' })).toBe(2026);
  });

  it('falls back through made date and last update', () => {
    expect(regulationYear({ laid_date: null, made_date: '2025-03-04' })).toBe(2025);
    expect(regulationYear({ laid_date: null, made_date: null, last_update: '2024-11-30T09:00:00Z' })).toBe(2024);
  });

  it('falls back to the year carried in the instrument title', () => {
    expect(regulationYear({ title: 'The Test (Amendment) Regulations 2023' })).toBe(2023);
  });

  it('falls back to the current year when nothing says otherwise', () => {
    expect(regulationYear({ title: 'The Untitled Regulations' })).toBe(new Date().getFullYear());
  });
});

describe('regulationSourceUrl', () => {
  it('addresses the instrument by year and number on legislation.gov.uk', () => {
    expect(regulationSourceUrl(2026, 412)).toBe('https://www.legislation.gov.uk/uksi/2026/412');
  });
});

describe('displayBillTitle', () => {
  it('drops a trailing [HL] tag and leaves other titles unchanged', () => {
    expect(displayBillTitle('Financial Services and Markets Bill [HL]')).toBe('Financial Services and Markets Bill');
    expect(displayBillTitle('Renters\' Rights Bill')).toBe('Renters\' Rights Bill');
  });

  it('matches a search for either the tagged or untagged title', () => {
    const stored = 'Financial Services and Markets Bill [HL]';
    expect(billTitleMatchesSearch(stored, 'Financial Services and Markets Bill')).toBe(true);
    expect(billTitleMatchesSearch(stored, 'Financial Services and Markets Bill [HL]')).toBe(true);
    expect(billTitleMatchesSearch(stored, 'Housing Bill')).toBe(false);
  });
});

describe('regulationMemorandumUrl', () => {
  it('points at the explanatory memorandum laid alongside it', () => {
    expect(regulationMemorandumUrl(2026, 412)).toBe('https://www.legislation.gov.uk/uksi/2026/412/memorandum/contents');
  });
});
