import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import RegulationPassageDiagram from '@/app/components/cards/RegulationPassageDiagram';
import type { ParliamentRegulation } from '@/app/types/parliament';
import approved from '../fixtures/reg-8rEjyTUy.json';
import tabled from '../fixtures/reg-z5Gku103.json';

describe('RegulationPassageDiagram', () => {
  it('renders a panel for each House laid before, plus an outcome panel', () => {
    const { container } = render(<RegulationPassageDiagram regulation={approved as ParliamentRegulation} />);
    expect(container.querySelectorAll('.passage-diagram__panel').length).toBeGreaterThanOrEqual(3);
  });

  it('shows approval for an affirmative instrument', () => {
    render(<RegulationPassageDiagram regulation={approved as ParliamentRegulation} />);
    expect(screen.getAllByText('Approval').length).toBeGreaterThan(0);
    expect(screen.getByText('Approved')).toBeInTheDocument();
  });

  it('shows a tabled prayer from the stored prayer status', () => {
    render(<RegulationPassageDiagram regulation={{ ...(tabled as ParliamentRegulation), procedure: 'negative' }} />);
    expect(screen.getAllByText('Prayer motion tabled').length).toBeGreaterThan(0);
  });
});
