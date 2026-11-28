import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import InvoiceInvestigation from '../pages/InvoiceInvestigation'
import { investigateInvoice } from '../services/investigationApi'
import type { InvestigationResponse } from '../types/investigation'

vi.mock('../services/investigationApi', () => ({
  investigateInvoice: vi.fn(),
}))

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

const blockedInvestigation: InvestigationResponse = {
  invoice_id: 'INV-10482',
  evaluation: {
    invoice_id: 'INV-10482',
    erp_invoice_status: 'DRAFT',
    evaluation_status: 'BLOCKED',
    line_count: 0,
    lines: [],
  },
  compliance_summary: {
    invoice_id: 'INV-10482',
    evaluation_status: 'BLOCKED',
    blocked_line_count: 1,
    exception_types: ['PRICE_EXCEPTION'],
    requires_human_review: true,
  },
  ai_explanation: 'Invoice requires human review.',
  model: 'qwen3',
  read_only: true,
  audit_event_id: 42,
  request_id: 'test-request-123',
}

describe('Invoice Investigation compliance review', () => {
  it('displays blocked invoice findings and required human review', async () => {
    vi.mocked(investigateInvoice).mockResolvedValueOnce(
      blockedInvestigation,
    )

    const user = userEvent.setup()
    render(<InvoiceInvestigation />)

    await user.click(
      screen.getByRole('button', { name: 'Investigate Invoice' }),
    )

    const review = await screen.findByRole('region', {
      name: 'Compliance Review',
    })

    expect(review.textContent).toContain('BLOCKED')
    expect(review.textContent).toContain('Blocked Lines')
    expect(review.textContent).toContain('1')
    expect(review.textContent).toContain('Human Review')
    expect(review.textContent).toContain('Required')
    expect(review.textContent).toContain('PRICE_EXCEPTION')

    expect(investigateInvoice).toHaveBeenCalledWith('INV-10482')
  })

  it('displays no human-review requirement for matched invoices', async () => {
    vi.mocked(investigateInvoice).mockResolvedValueOnce({
      ...blockedInvestigation,
      evaluation: {
        ...blockedInvestigation.evaluation,
        evaluation_status: 'MATCHED',
      },
      compliance_summary: {
        invoice_id: 'INV-10482',
        evaluation_status: 'MATCHED',
        blocked_line_count: 0,
        exception_types: [],
        requires_human_review: false,
      },
    })

    const user = userEvent.setup()
    render(<InvoiceInvestigation />)

    await user.click(
      screen.getByRole('button', { name: 'Investigate Invoice' }),
    )

    const review = await screen.findByRole('region', {
      name: 'Compliance Review',
    })

    expect(review.textContent).toContain('Not required')
    expect(review.textContent).toContain(
      'No matching exceptions detected.',
    )
  })
})
