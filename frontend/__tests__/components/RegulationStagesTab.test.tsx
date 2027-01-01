import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import RegulationStagesTab from '@/app/components/cards/RegulationStagesTab';
import type { ParliamentRegulation } from '@/app/types/parliament';
import approved from '../fixtures/reg-8rEjyTUy.json';
import tabled from '../fixtures/reg-z5Gku103.json';

describe('RegulationStagesTab', () => {
  it('lists recorded steps for an approved instrument', () => {
    render(<RegulationStagesTab regulation={approved as ParliamentRegulation} />);
    expect(screen.getAllByRole('listitem').length).toBeGreaterThan(0);
    expect(screen.getByText('Approved')).toBeInTheDocument();
  });

  it('shows a tabled prayer from the regulation record', () => {
    render(<RegulationStagesTab regulation={tabled as ParliamentRegulation} />);
    expect(screen.getByText('Prayer motion tabled')).toBeInTheDocument();
  });
});
