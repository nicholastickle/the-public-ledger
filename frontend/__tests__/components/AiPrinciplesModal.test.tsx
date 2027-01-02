import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AiPrinciplesModal from '@/app/components/hero/AiPrinciplesModal';

describe('AiPrinciplesModal', () => {
  it('renders nothing while closed', () => {
    render(<AiPrinciplesModal isOpen={false} onClose={() => {}} />);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('says plainly that the AI votes shown are examples', () => {
    render(<AiPrinciplesModal isOpen onClose={() => {}} />);
    expect(screen.getByRole('dialog', { name: 'AI voting principles' })).toBeInTheDocument();
    expect(screen.getByText(/AI votes shown today are examples/)).toBeInTheDocument();
  });

  it('closes from its close button', () => {
    const onClose = vi.fn();
    render(<AiPrinciplesModal isOpen onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onClose).toHaveBeenCalled();
  });
});
