import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ApprovalsWorkspace from '../pages/ApprovalsWorkspace'
import { recordExceptionReviewDecision } from '../services/approvalApi'

const { mockRoles } = vi.hoisted(() => ({
  mockRoles: ['finance_analyst'] as string[],
}))

vi.mock('../auth/keycloak', () => ({
  default: {
    tokenParsed: {
      realm_access: {
        roles: mockRoles,
      },
    },
  },
}))

vi.mock('../services/approvalApi', () => ({
  fetchApprovals: vi.fn().mockResolvedValue([
    {
      approval_id: 101,
      invoice_id: 'INV-10482',
      proposed_action: 'Review invoice matching exception',
      requested_by: 'finance-analyst-1',
      status: 'PENDING_APPROVAL',
      decided_by: null,
      decision_reason: null,
      created_at: '2026-11-25T12:00:00Z',
      decided_at: null,
    },
  ]),
  createApproval: vi.fn(),
  recordExceptionReviewDecision: vi.fn(),
}))

afterEach(() => {
  cleanup()
  mockRoles.splice(0, mockRoles.length, 'finance_analyst')
})

describe('Approvals Workspace role restrictions', () => {
  it('hides exception-review controls from finance analysts', async () => {
    render(<ApprovalsWorkspace />)

    expect(await screen.findByText('INV-10482')).toBeDefined()

    expect(
      screen.queryByRole('button', { name: 'Review Exception' }),
    ).toBeNull()

    expect(
      screen.queryByRole('button', { name: 'Approve Review' }),
    ).toBeNull()

    expect(
      screen.queryByRole('button', { name: 'Reject Review' }),
    ).toBeNull()
  })
})


describe('Approvals Workspace approver access', () => {
  it('shows decision controls to finance approvers and requires a reason', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const user = userEvent.setup()

    render(<ApprovalsWorkspace />)

    expect(await screen.findByText('INV-10482')).toBeDefined()

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    expect(screen.getByText('Exception Review #101')).toBeDefined()

    const approveButton = screen.getByRole('button', {
      name: 'Approve Review',
    })

    const rejectButton = screen.getByRole('button', {
      name: 'Reject Review',
    })

    expect((approveButton as HTMLButtonElement).disabled).toBe(true)
    expect((rejectButton as HTMLButtonElement).disabled).toBe(true)

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Invoice exception evidence reviewed and verified.',
    )

    expect((approveButton as HTMLButtonElement).disabled).toBe(false)
    expect((rejectButton as HTMLButtonElement).disabled).toBe(false)
  })
})


describe('Approvals Workspace decision submission', () => {
  it('submits an approved exception-review decision with a reason', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const decisionApi = vi.mocked(recordExceptionReviewDecision)
    decisionApi.mockResolvedValueOnce({
      approval_id: 101,
      invoice_id: 'INV-10482',
      proposed_action: 'Review invoice matching exception',
      requested_by: 'finance-analyst-1',
      status: 'APPROVED',
      decided_by: 'finance-approver-1',
      decision_reason: 'Invoice evidence verified.',
      created_at: '2026-11-25T12:00:00Z',
      decided_at: '2026-11-25T13:00:00Z',
    })

    const user = userEvent.setup()

    render(<ApprovalsWorkspace />)

    await screen.findByText('INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Invoice evidence verified.',
    )

    await user.click(
      screen.getByRole('button', { name: 'Approve Review' }),
    )

    expect(
      await screen.findByText('Exception review #101 approved.'),
    ).toBeDefined()

    expect(decisionApi).toHaveBeenCalledWith(
      101,
      'APPROVED',
      'Invoice evidence verified.',
    )
  })
})


describe('Approvals Workspace rejection submission', () => {
  it('submits a rejected exception-review decision with a reason', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const decisionApi = vi.mocked(recordExceptionReviewDecision)
    decisionApi.mockClear()
    decisionApi.mockResolvedValueOnce({
      approval_id: 101,
      invoice_id: 'INV-10482',
      proposed_action: 'Review invoice matching exception',
      requested_by: 'finance-analyst-1',
      status: 'REJECTED',
      decided_by: 'finance-approver-1',
      decision_reason: 'Invoice evidence is insufficient.',
      created_at: '2026-11-25T12:00:00Z',
      decided_at: '2026-11-25T13:00:00Z',
    })

    const user = userEvent.setup()
    render(<ApprovalsWorkspace />)

    await screen.findByText('INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Invoice evidence is insufficient.',
    )

    await user.click(
      screen.getByRole('button', { name: 'Reject Review' }),
    )

    expect(
      await screen.findByText('Exception review #101 rejected.'),
    ).toBeDefined()

    expect(decisionApi).toHaveBeenCalledExactlyOnceWith(
      101,
      'REJECTED',
      'Invoice evidence is insufficient.',
    )
  })
})


describe('Approvals Workspace duplicate-submission protection', () => {
  it('prevents duplicate decision submissions while the API is pending', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const decisionApi = vi.mocked(recordExceptionReviewDecision)
    decisionApi.mockReset()

    let resolveDecision!: (value: Awaited<ReturnType<typeof recordExceptionReviewDecision>>) => void

    decisionApi.mockImplementationOnce(
      () => new Promise((resolve) => {
        resolveDecision = resolve
      }),
    )

    const user = userEvent.setup()
    render(<ApprovalsWorkspace />)

    await screen.findByText('INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Evidence reviewed and verified.',
    )

    await user.click(
      screen.getByRole('button', { name: 'Approve Review' }),
    )

    const submittingButtons = screen.getAllByRole('button', {
      name: 'Submitting...',
    })

    expect(submittingButtons).toHaveLength(2)

    for (const button of submittingButtons) {
      expect((button as HTMLButtonElement).disabled).toBe(true)
    }

    expect(decisionApi).toHaveBeenCalledTimes(1)

    resolveDecision({
      approval_id: 101,
      invoice_id: 'INV-10482',
      proposed_action: 'Review invoice matching exception',
      requested_by: 'finance-analyst-1',
      status: 'APPROVED',
      decided_by: 'finance-approver-1',
      decision_reason: 'Evidence reviewed and verified.',
      created_at: '2026-11-25T12:00:00Z',
      decided_at: '2026-11-25T13:00:00Z',
    })

    expect(
      await screen.findByText('Exception review #101 approved.'),
    ).toBeDefined()
  })
})


describe('Approvals Workspace API error handling', () => {
  it('displays an authorization error when the decision API rejects access', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const decisionApi = vi.mocked(recordExceptionReviewDecision)
    decisionApi.mockReset()
    decisionApi.mockRejectedValueOnce(
      new Error('403 Forbidden: You do not have permission to approve this request.'),
    )

    const user = userEvent.setup()
    render(<ApprovalsWorkspace />)

    await screen.findByText('INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Reviewed invoice supporting documents.',
    )

    await user.click(
      screen.getByRole('button', { name: 'Approve Review' }),
    )

    expect(
      await screen.findByRole('alert'),
    ).toHaveProperty(
      'textContent',
      '403 Forbidden: You do not have permission to approve this request.',
    )

    expect(decisionApi).toHaveBeenCalledTimes(1)

    expect(
      screen.queryByText('Exception review #101 approved.'),
    ).toBeNull()
  })
})


describe('Approvals Workspace conflict handling', () => {
  it('displays a conflict when an approval is no longer pending', async () => {
    mockRoles.splice(0, mockRoles.length, 'finance_approver')

    const decisionApi = vi.mocked(recordExceptionReviewDecision)
    decisionApi.mockReset()
    decisionApi.mockRejectedValueOnce(
      new Error('409 Conflict: This approval is no longer pending.'),
    )

    const user = userEvent.setup()
    render(<ApprovalsWorkspace />)

    await screen.findByText('INV-10482')

    await user.click(
      screen.getByRole('button', { name: 'Review Exception' }),
    )

    await user.type(
      screen.getByLabelText('Decision Reason'),
      'Invoice supporting documents reviewed.',
    )

    await user.click(
      screen.getByRole('button', { name: 'Approve Review' }),
    )

    expect(
      await screen.findByRole('alert'),
    ).toHaveProperty(
      'textContent',
      '409 Conflict: This approval is no longer pending.',
    )

    expect(decisionApi).toHaveBeenCalledTimes(1)

    expect(
      screen.queryByText('Exception review #101 approved.'),
    ).toBeNull()

    expect(
      screen.getByRole('button', { name: 'Approve Review' }),
    ).toHaveProperty('disabled', false)
  })
})
