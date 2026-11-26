import keycloak from '../auth/keycloak'

export interface AuditEvent {
  event_id: number
  invoice_id: string
  event_type: string
  actor_id: string
  actor_type: string
  request_id: string | null
  event_data: Record<string, unknown>
  created_at: string
}

export async function fetchAuditHistory(
  limit = 20,
  offset = 0,
  invoiceId?: string,
): Promise<AuditEvent[]> {
  if (!Number.isSafeInteger(limit) || limit < 1 || limit > 100) {
    throw new Error('Audit history limit must be between 1 and 100.')
  }

  if (!Number.isSafeInteger(offset) || offset < 0) {
    throw new Error('Audit history offset must be zero or greater.')
  }

  if (!keycloak.authenticated) {
    throw new Error('Please sign in to view audit history.')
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

  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  })

  if (invoiceId !== undefined) {
    const cleanInvoiceId = invoiceId.trim()

    if (!cleanInvoiceId) {
      throw new Error('Please enter a valid invoice ID.')
    }

    params.set('invoice_id', cleanInvoiceId)
  }

  let response: Response

  try {
    response = await fetch(`/api/v1/audit-events?${params.toString()}`, {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: 'application/json',
      },
    })
  } catch {
    throw new Error('Cannot connect to the audit history service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to view audit history.')
    }

    if (response.status === 422) {
      throw new Error('Invalid audit history filter or pagination.')
    }

    throw new Error('Unable to load audit history. Please try again.')
  }

  return (await response.json()) as AuditEvent[]
}
