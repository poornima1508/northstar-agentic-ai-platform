import keycloak from '../auth/keycloak'

export interface Invoice {
  invoice_id: string
  supplier_id: string
  po_id: string
  supplier_invoice_number: string
  invoice_date: string
  due_date: string
  currency_code: string
  total_amount: string
  erp_invoice_status: string
}

export interface InvoiceListResponse {
  items: Invoice[]
  total: number
  limit: number
  offset: number
}

export async function fetchInvoices(
  limit = 20,
  offset = 0,
): Promise<InvoiceListResponse> {
  if (!keycloak.authenticated) {
    throw new Error('Please sign in to view invoices.')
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
      `/api/v1/invoices?limit=${encodeURIComponent(limit)}&offset=${encodeURIComponent(offset)}`,
      {
        method: 'GET',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          Accept: 'application/json',
        },
      },
    )
  } catch {
    throw new Error('Cannot connect to the invoice service.')
  }

  if (!response.ok) {
    if (response.status === 401) {
      throw new Error('Your session has expired. Please sign in again.')
    }

    if (response.status === 403) {
      throw new Error('You do not have permission to view invoices.')
    }

    throw new Error('Unable to load invoices. Please try again.')
  }

  return (await response.json()) as InvoiceListResponse
}
