import keycloak from '../auth/keycloak'

export interface DashboardMetricsResponse {
  blocked_invoices: number
  ai_investigations: number
  pending_approvals: number
}

export async function fetchDashboardMetrics(): Promise<DashboardMetricsResponse> {
  if (!keycloak.authenticated) {
    throw new Error('Please sign in to view dashboard metrics.')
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
    response = await fetch('/api/v1/dashboard/metrics', {
      method: 'GET',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        Accept: 'application/json',
      },
    })
  } catch {
    throw new Error('Cannot connect to the dashboard metrics service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to view dashboard metrics.')
    }

    throw new Error('Unable to load dashboard metrics. Please try again.')
  }

  const data: unknown = await response.json()

  if (
    typeof data !== 'object' ||
    data === null ||
    !('blocked_invoices' in data) ||
    typeof data.blocked_invoices !== 'number' ||
    !Number.isSafeInteger(data.blocked_invoices) ||
    data.blocked_invoices < 0 ||
    !('ai_investigations' in data) ||
    typeof data.ai_investigations !== 'number' ||
    !Number.isSafeInteger(data.ai_investigations) ||
    data.ai_investigations < 0 ||
    !('pending_approvals' in data) ||
    typeof data.pending_approvals !== 'number' ||
    !Number.isSafeInteger(data.pending_approvals) ||
    data.pending_approvals < 0
  ) {
    throw new Error('Dashboard metrics service returned invalid data.')
  }

  return {
    blocked_invoices: data.blocked_invoices,
    ai_investigations: data.ai_investigations,
    pending_approvals: data.pending_approvals,
  }
}
