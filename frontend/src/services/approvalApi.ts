
import keycloak from '../auth/keycloak'

export interface ApprovalRequest {
  approval_id: number
  invoice_id: string
  proposed_action: string
  requested_by: string
  status: 'PENDING_APPROVAL' | 'APPROVED' | 'REJECTED'
  decided_by: string | null
  decision_reason: string | null
  created_at: string
  decided_at: string | null
}

export async function fetchApprovals(
  limit = 20,
  offset = 0,
): Promise<ApprovalRequest[]> {
  if (!keycloak.authenticated) {
    throw new Error('Please sign in to view approvals.')
  }

  try {
    await keycloak.updateToken(30)
  } catch {
    throw new Error('Your session has expired. Please sign in again.')
  }

  const accessToken = keycloak.token

  if (!accessToken) {
    throw new Error('Authentication token is unavailable.')
  }

  let response: Response

  try {
    response = await fetch(
      `/api/v1/approvals?limit=${encodeURIComponent(limit)}&offset=${encodeURIComponent(offset)}`,
      {
        method: 'GET',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          Accept: 'application/json',
        },
      },
    )
  } catch {
    throw new Error('Cannot connect to the approval service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to view approvals.')
    }

    throw new Error('Unable to load approvals. Please try again.')
  }

  return (await response.json()) as ApprovalRequest[]
}

export async function createApproval(
  invoiceId: string,
  proposedAction: string,
): Promise<ApprovalRequest> {
  if (!keycloak.authenticated) {
    throw new Error('Please sign in to request approval.')
  }

  try {
    await keycloak.updateToken(30)
  } catch {
    throw new Error('Your session has expired. Please sign in again.')
  }

  const accessToken = keycloak.token

  if (!accessToken) {
    throw new Error('Authentication token is unavailable.')
  }

  let response: Response

  try {
    response = await fetch('/api/v1/approvals', {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'Content-Type': 'application/json',
        Accept: 'application/json',
      },
      body: JSON.stringify({
        invoice_id: invoiceId.trim(),
        proposed_action: proposedAction.trim(),
      }),
    })
  } catch {
    throw new Error('Cannot connect to the approval service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to request approval.')
    }

    if (response.status === 404) {
      throw new Error('Invoice not found or has no matching lines.')
    }

    if (response.status === 409) {
      throw new Error(
        'This invoice has no blocked matching exceptions requiring approval.',
      )
    }

    if (response.status === 422) {
      throw new Error('Please enter a valid invoice ID and proposed action.')
    }

    if (response.status === 400) {
      throw new Error('Invalid approval request.')
    }

    throw new Error(
      'Unable to create approval request. Please try again.',
    )
  }

  return (await response.json()) as ApprovalRequest
}

export async function recordExceptionReviewDecision(
  approvalId: number,
  decisionStatus: 'APPROVED' | 'REJECTED',
  reason: string,
): Promise<ApprovalRequest> {
  const cleanReason = reason.trim()

  if (!Number.isSafeInteger(approvalId) || approvalId <= 0) {
    throw new Error('Invalid approval request ID.')
  }

  if (!cleanReason || cleanReason.length > 2000) {
    throw new Error('Enter a decision reason between 1 and 2000 characters.')
  }

  if (!keycloak.authenticated) {
    throw new Error('Please sign in to review approval requests.')
  }

  try {
    await keycloak.updateToken(30)
  } catch {
    throw new Error('Your session has expired. Please sign in again.')
  }

  const accessToken = keycloak.token

  if (!accessToken) {
    throw new Error('Authentication token is unavailable.')
  }

  let response: Response

  try {
    response = await fetch(
      `/api/v1/approvals/${approvalId}/exception-review/decision`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          decision_status: decisionStatus,
          reason: cleanReason,
        }),
      },
    )
  } catch {
    throw new Error('Cannot connect to the approval service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error(
        'You are not authorized to make this exception-review decision.',
      )
    }

    if (response.status === 404) {
      throw new Error('Approval request not found.')
    }

    if (response.status === 409) {
      throw new Error(
        'This request cannot be decided. It may already have been reviewed.',
      )
    }

    if (response.status === 422) {
      throw new Error('Please enter a valid decision and reason.')
    }

    throw new Error('Unable to record the decision. Please try again.')
  }

  return (await response.json()) as ApprovalRequest
}
