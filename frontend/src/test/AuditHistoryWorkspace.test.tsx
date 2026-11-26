import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import AuditHistoryWorkspace from '../pages/AuditHistoryWorkspace'
import { fetchAuditHistory } from '../services/auditHistoryApi'

vi.mock('../services/auditHistoryApi', () => ({
  fetchAuditHistory: vi.fn(),
}))

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

describe('Audit History Workspace', () => {
  it('displays audit events returned by the API', async () => {
    vi.mocked(fetchAuditHistory).mockResolvedValueOnce([
      {
        event_id: 74,
        invoice_id: 'INV-10482',
        event_type: 'INVESTIGATION_COMPLETED',
        actor_id: 'finance-analyst-1',
        actor_type: 'USER',
        request_id: 'request-123',
        event_data: {
          model: 'qwen3:4b-q4_K_M',
          read_only: true,
          evaluation_status: 'BLOCKED',
        },
        created_at: '2026-11-26T17:17:31Z',
      },
    ])

    render(<AuditHistoryWorkspace />)

    expect(
      await screen.findByText('INV-10482'),
    ).toBeDefined()

    expect(
      screen.getByText('INVESTIGATION COMPLETED'),
    ).toBeDefined()

    expect(
      screen.getByText('74'),
    ).toBeDefined()

    expect(fetchAuditHistory).toHaveBeenCalledWith(
      20,
      0,
      undefined,
    )
  })

  it('filters audit events by invoice ID', async () => {
    const api = vi.mocked(fetchAuditHistory)

    api.mockResolvedValue([
      {
        event_id: 74,
        invoice_id: 'INV-10482',
        event_type: 'INVESTIGATION_COMPLETED',
        actor_id: 'finance-analyst-1',
        actor_type: 'USER',
        request_id: 'request-123',
        event_data: {},
        created_at: '2026-11-26T17:17:31Z',
      },
    ])

    const user = userEvent.setup()

    render(<AuditHistoryWorkspace />)

    await screen.findByText('INV-10482')

    await user.type(
      screen.getByLabelText('Invoice ID'),
      'INV-10482',
    )

    await user.click(
      screen.getByRole('button', { name: 'Apply Filter' }),
    )

    expect(api).toHaveBeenCalledWith(
      20,
      0,
      'INV-10482',
    )
  })


  it('clears the invoice filter', async () => {
    const api = vi.mocked(fetchAuditHistory)

    api.mockResolvedValue([
      {
        event_id: 74,
        invoice_id: 'INV-10482',
        event_type: 'INVESTIGATION_COMPLETED',
        actor_id: 'finance-analyst-1',
        actor_type: 'USER',
        request_id: 'request-123',
        event_data: {},
        created_at: '2026-11-26T17:17:31Z',
      },
    ])

    const user = userEvent.setup()

    render(<AuditHistoryWorkspace />)

    await screen.findByText('INV-10482')

    const invoiceInput = screen.getByLabelText('Invoice ID')

    await user.type(invoiceInput, 'INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Apply Filter' }),
    )

    expect(api).toHaveBeenCalledWith(20, 0, 'INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Clear' }),
    )

    expect((invoiceInput as HTMLInputElement).value).toBe('')

    await vi.waitFor(() => {
      expect(api).toHaveBeenLastCalledWith(20, 0, undefined)
    })
  })


  it('expands and collapses audit event details', async () => {
    vi.mocked(fetchAuditHistory).mockResolvedValueOnce([
      {
        event_id: 74,
        invoice_id: 'INV-10482',
        event_type: 'INVESTIGATION_COMPLETED',
        actor_id: 'finance-analyst-1',
        actor_type: 'USER',
        request_id: 'request-123',
        event_data: {
          model: 'qwen3:4b-q4_K_M',
          read_only: true,
          evaluation_status: 'BLOCKED',
        },
        created_at: '2026-11-26T17:17:31Z',
      },
    ])

    const user = userEvent.setup()

    render(<AuditHistoryWorkspace />)

    await screen.findByText('INV-10482')

    const viewButton = screen.getByRole('button', { name: 'View' })

    expect(viewButton.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText(/finance-analyst-1/)).toBeNull()

    await user.click(viewButton)

    const hideButton = screen.getByRole('button', { name: 'Hide' })

    expect(hideButton.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByText(/finance-analyst-1/)).toBeDefined()
    expect(screen.getByText(/request-123/)).toBeDefined()
    expect(screen.getByText(/qwen3:4b-q4_K_M/)).toBeDefined()
    expect(screen.getByText(/BLOCKED/)).toBeDefined()

    await user.click(hideButton)

    expect(
      screen.getByRole('button', { name: 'View' })
        .getAttribute('aria-expanded'),
    ).toBe('false')

    expect(screen.queryByText(/finance-analyst-1/)).toBeNull()
    expect(screen.queryByText(/request-123/)).toBeNull()
  })


  it('displays an error when the audit API fails', async () => {
    vi.mocked(fetchAuditHistory).mockRejectedValueOnce(
      new Error('Unable to retrieve audit events.'),
    )

    render(<AuditHistoryWorkspace />)

    const alert = await screen.findByRole('alert')

    expect(alert.textContent).toContain(
      'Unable to retrieve audit events.',
    )

    expect(screen.queryByText('INV-10482')).toBeNull()
  })


  it('navigates between audit history pages', async () => {
    const api = vi.mocked(fetchAuditHistory)

    const firstPage = Array.from({ length: 20 }, (_, index) => ({
      event_id: index + 1,
      invoice_id: `INV-${10000 + index}`,
      event_type: 'INVESTIGATION_COMPLETED',
      actor_id: 'finance-analyst-1',
      actor_type: 'USER',
      request_id: `request-${index + 1}`,
      event_data: {},
      created_at: '2026-11-26T17:17:31Z',
    }))

    api.mockResolvedValueOnce(firstPage)
      .mockResolvedValueOnce([
        {
          event_id: 21,
          invoice_id: 'INV-20001',
          event_type: 'INVESTIGATION_COMPLETED',
          actor_id: 'finance-analyst-1',
          actor_type: 'USER',
          request_id: 'request-21',
          event_data: {},
          created_at: '2026-11-26T17:17:31Z',
        },
      ])
      .mockResolvedValueOnce(firstPage)

    const user = userEvent.setup()

    render(<AuditHistoryWorkspace />)

    await screen.findByText('INV-10000')

    expect(api).toHaveBeenCalledWith(20, 0, undefined)

    await user.click(
      screen.getByRole('button', { name: 'Next' }),
    )

    expect(await screen.findByText('INV-20001')).toBeDefined()
    expect(api).toHaveBeenCalledWith(20, 20, undefined)
    expect(screen.getByText('Page 2')).toBeDefined()

    await user.click(
      screen.getByRole('button', { name: 'Previous' }),
    )

    expect(await screen.findByText('INV-10000')).toBeDefined()
    expect(api).toHaveBeenLastCalledWith(20, 0, undefined)
    expect(screen.getByText('Page 1')).toBeDefined()
  })

})
