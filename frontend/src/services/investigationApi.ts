
import keycloak from '../auth/keycloak'
import type { InvestigationResponse } from '../types/investigation'

export async function investigateInvoice(
  invoiceId: string,
): Promise<InvestigationResponse> {
  const normalizedInvoiceId = invoiceId.trim()

  if (!normalizedInvoiceId) {
    throw new Error('Invoice ID is required.')
  }

  if (!keycloak.authenticated) {
    throw new Error('Please sign in before investigating an invoice.')
  }

  try {
    await keycloak.updateToken(30)
  } catch {
    throw new Error('Your session has expired. Please sign in again.')
  }

  const accessToken = keycloak.token

  if (!accessToken) {
    throw new Error('Authentication token is unavailable. Please sign in again.')
  }

  let response: Response

  try {
    response = await fetch(
      `/api/v1/invoices/${encodeURIComponent(normalizedInvoiceId)}/investigations`,
      {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          Accept: 'application/json',
        },
      },
    )
  } catch {
    throw new Error('Cannot connect to the investigation service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to investigate invoices.')
    }

    if (response.status === 404) {
      throw new Error('Invoice not found.')
    }

    throw new Error('Investigation could not be completed. Please try again.')
  }

  return (await response.json()) as InvestigationResponse
}
