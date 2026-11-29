import { test, expect } from '@playwright/test'

test('invoice investigation validates input and handles missing invoices', async ({
  page,
}) => {
  await page.route('**/src/auth/initializeAuth.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: 'export function initializeAuth() { return Promise.resolve(true) }',
    })
  })

  await page.route('**/src/auth/keycloak.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: `
        export default {
          authenticated: true,
          token: 'playwright-test-token',
          tokenParsed: { realm_access: { roles: ['finance_analyst'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  await page.route('**/api/v1/invoices?*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [],
        total: 0,
        limit: 1,
        offset: 0,
      }),
    })
  })

  await page.route('**/api/v1/dashboard/metrics', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        blocked_invoices: 0,
        ai_investigations: 0,
        pending_approvals: 0,
      }),
    })
  })

  let investigationRequests = 0

  await page.route('**/api/v1/invoices/*/investigations', async (route) => {
    investigationRequests += 1

    expect(route.request().method()).toBe('POST')
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-test-token',
    )
    expect(new URL(route.request().url()).pathname).toBe(
      '/api/v1/invoices/INV-NOT-FOUND/investigations',
    )

    await route.fulfill({
      status: 404,
      body: 'Invoice not found',
    })
  })

  await page.goto('/')

  await page.getByRole('button', {
    name: 'AI Investigations',
  }).click()

  await expect(
    page.getByRole('heading', { name: 'AI Invoice Investigation' }),
  ).toBeVisible()

  const invoiceInput = page.getByRole('textbox', {
    name: 'Invoice ID',
  })

  const investigateButton = page.getByRole('button', {
    name: 'Investigate Invoice',
  })

  await invoiceInput.fill('')

  await expect(investigateButton).toBeDisabled()
  expect(investigationRequests).toBe(0)

  await invoiceInput.fill('INV-NOT-FOUND')

  await expect(investigateButton).toBeEnabled()

  await investigateButton.click()

  await expect(page.getByRole('alert')).toHaveText(
    'Invoice not found.',
  )

  expect(investigationRequests).toBe(1)
})

test('successful investigation displays evidence and requires explicit human review', async ({
  page,
}) => {
  await page.route('**/src/auth/initializeAuth.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: 'export function initializeAuth() { return Promise.resolve(true) }',
    })
  })

  await page.route('**/src/auth/keycloak.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: `
        export default {
          authenticated: true,
          token: 'playwright-test-token',
          tokenParsed: { realm_access: { roles: ['finance_analyst'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  let investigationRequests = 0
  let approvalRequests = 0

  await page.route('**/api/v1/invoices/*/investigations', async (route) => {
    investigationRequests += 1

    expect(route.request().method()).toBe('POST')
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-test-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        invoice_id: 'INV-10482',
        evaluation: {
          invoice_id: 'INV-10482',
          erp_invoice_status: 'BLOCKED',
          evaluation_status: 'BLOCKED',
          line_count: 1,
          lines: [
            {
              invoice_line_id: 1,
              item_description: 'Industrial Pump',
              status: 'BLOCKED',
              exceptions: ['PRICE_EXCEPTION'],
              price_check: {
                po_unit_price: 100,
                invoice_unit_price: 120,
                price_difference: 20,
                variance_percent: 20,
                tolerance_percent: 5,
                exceeds_tolerance: true,
                status: 'PRICE_EXCEPTION',
              },
              quantity_check: {
                po_quantity: 10,
                received_quantity: 10,
                invoiced_quantity: 10,
                missing_receipt_quantity: 0,
                exceeds_ordered: false,
                exceeds_received: false,
                status: 'PASS',
              },
            },
          ],
        },
        compliance_summary: {
          invoice_id: 'INV-10482',
          evaluation_status: 'BLOCKED',
          blocked_line_count: 1,
          exception_types: ['PRICE_EXCEPTION'],
          requires_human_review: true,
        },
        ai_explanation:
          'The invoice price exceeds the purchase order price by 20%. Human review is recommended.',
        model: 'qwen3-test-model',
        read_only: true,
        audit_event_id: 501,
        request_id: 'playwright-request-001',
      }),
    })
  })

  await page.route('**/api/v1/**', async (route) => {
    if (route.request().url().includes('/investigations')) {
      await route.fallback()
      return
    }

    if (
      route.request().method() === 'POST' &&
      new URL(route.request().url()).pathname === '/api/v1/approvals'
    ) {
      approvalRequests += 1

      expect(route.request().headers()['authorization']).toBe(
        'Bearer playwright-test-token',
      )

      expect(route.request().postDataJSON()).toEqual({
        invoice_id: 'INV-10482',
        proposed_action: 'Review and resolve invoice matching exceptions',
      })

      await route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          approval_id: 601,
          invoice_id: 'INV-10482',
          proposed_action: 'Review and resolve invoice matching exceptions',
          requested_by: 'finance_analyst_demo',
          status: 'PENDING_APPROVAL',
          decided_by: null,
          decision_reason: null,
          created_at: '2026-11-29T12:00:00Z',
          decided_at: null,
        }),
      })
      return
    }

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: '{}',
    })
  })

  await page.goto('/')

  await page.getByRole('button', {
    name: 'AI Investigations',
  }).click()

  await page.getByRole('textbox', {
    name: 'Invoice ID',
  }).fill('INV-10482')

  await page.getByRole('button', {
    name: 'Investigate Invoice',
  }).click()

  await expect(page.getByRole('status').filter({
    hasText: 'Investigation completed for INV-10482',
  })).toBeVisible()

  await expect(page.getByText('Industrial Pump')).toBeVisible()
  await expect(page.getByText('20%', { exact: true })).toBeVisible()

  await expect(page.getByText(
    'The invoice price exceeds the purchase order price by 20%. Human review is recommended.',
  )).toBeVisible()

  await expect(page.getByText('Audit event ID: 501', {
    exact: false,
  })).toBeVisible()

  await expect(page.getByText('Request ID: playwright-request-001')).toBeVisible()

  const complianceReview = page.getByRole('region', {
    name: 'Compliance Review',
  })

  await expect(complianceReview).toContainText('Required')

  await expect(
    page.getByRole('button', {
      name: 'Request Exception Review',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', {
      name: 'Read-only investigation',
    }),
  ).toBeVisible()

  expect(investigationRequests).toBe(1)
  expect(approvalRequests).toBe(0)

  const reviewButton = page.getByRole('button', {
    name: 'Request Exception Review',
  })

  await reviewButton.click()

  await expect(page.getByRole('status').filter({
    hasText: 'Approval request #601 created successfully.',
  })).toBeVisible()

  await expect(page.getByRole('button', {
    name: 'Review Requested',
  })).toBeDisabled()

  expect(approvalRequests).toBe(1)
})
