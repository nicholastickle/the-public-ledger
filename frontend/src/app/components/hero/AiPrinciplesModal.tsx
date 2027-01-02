'use client';

import Modal from '../ui/Modal';

const PRINCIPLES = [
  { title: 'Same question, same text', body: 'Every model gets the full bill and one neutrally worded question.' },
  { title: 'No peeking', body: 'No model sees the public tally, Parliament’s result or another model’s answer first.' },
  { title: 'Reasons on show', body: 'Each vote is published with its reasons, the exact model version and the date.' },
  { title: 'Counted apart', body: 'AI votes never count towards the public tally.' },
];

export default function AiPrinciplesModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  if (!isOpen) return null;
  return (
    <Modal onClose={onClose} labelledBy="ai-principles-title">
      <div data-modal-fit className="flex flex-col gap-lg p-sm sm:p-lg">
        <h2 id="ai-principles-title" className="ledger-headline text-display-md" style={{ color: 'var(--color-parchment)' }}>
          AI voting principles
        </h2>
        <p className="text-body-md" style={{ color: 'var(--color-aged-gold-light)' }}>
          These are draft rules. The models are not connected yet, so the AI votes shown today are examples.
        </p>
        <dl className="flex flex-col gap-md">
          {PRINCIPLES.map(p => (
            <div key={p.title}>
              <dt className="text-body-lg font-semibold" style={{ color: 'var(--color-parchment)' }}>{p.title}</dt>
              <dd className="text-body-md" style={{ color: 'rgba(250,246,237,0.82)' }}>{p.body}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Modal>
  );
}
