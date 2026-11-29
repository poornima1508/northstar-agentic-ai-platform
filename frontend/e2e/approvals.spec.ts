import { test, expect } from '@playwright/test'

test('Finance Manager approves a pending exception review', async ({ page }) => {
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
          token: 'playwright-manager-token',
          tokenParsed: { realm_access: { roles: ['finance_approver'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  const pendingApproval = {
    approval_id: 601,
    invoice_id: 'INV-10482',
    proposed_action: 'Review and resolve invoice matching exceptions',
    requested_by: 'finance_analyst_demo',
    status: 'PENDING_APPROVAL',
    decided_by: null,
    decision_reason: null,
    created_at: '2026-11-29T12:00:00Z',
    decided_at: null,
  }

  let decisionRequests = 0
  let decisionRecorded = false

  await page.route('**/api/v1/approvals?*', async (route) => {
    expect(route.request().method()).toBe('GET')
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-manager-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        decisionRecorded
          ? {
              ...pendingApproval,
              status: 'APPROVED',
              decided_by: 'finance_manager_demo',
              decision_reason: 'Verified purchase order evidence.',
              decided_at: '2026-11-29T13:00:00Z',
            }
          : pendingApproval,
      ]),
    })
  })

  await page.route(
    '**/api/v1/approvals/601/exception-review/decision',
    async (route) => {
      decisionRequests += 1

      expect(route.request().method()).toBe('POST')
      expect(route.request().headers()['authorization']).toBe(
        'Bearer playwright-manager-token',
      )
      expect(route.request().postDataJSON()).toEqual({
        decision_status: 'APPROVED',
        reason: 'Verified purchase order evidence.',
      })

      decisionRecorded = true

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ...pendingApproval,
          status: 'APPROVED',
          decided_by: 'finance_manager_demo',
          decision_reason: 'Verified purchase order evidence.',
          decided_at: '2026-11-29T13:00:00Z',
        }),
      })
    },
  )

  await page.route('**/api/v1/**', async (route) => {
    await route.fallback()
  })

  await page.goto('/')

  await page.getByRole('button', { name: 'Approvals' }).click()

  await expect(
    page.getByRole('heading', { name: 'Approval Management' }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', { name: 'Request Invoice Approval' }),
  ).toHaveCount(0)

  await expect(page.getByRole('cell', { name: 'INV-10482' })).toBeVisible()

  await page.getByRole('button', { name: 'Review Exception' }).click()

  await expect(
    page.getByRole('heading', { name: 'Exception Review #601' }),
  ).toBeVisible()

  const approveButton = page.getByRole('button', { name: 'Approve Review' })

  await expect(approveButton).toBeDisabled()

  await page.getByRole('textbox', { name: 'Decision Reason' }).fill(
    'Verified purchase order evidence.',
  )

  await expect(approveButton).toBeEnabled()
  await approveButton.click()

  await expect(
    page.getByRole('status').filter({
      hasText: 'Exception review #601 approved.',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('row', { name: /601.*INV-10482/ }),
  ).toContainText('APPROVED')

  await expect(
    page.getByRole('button', { name: 'Review Exception' }),
  ).toHaveCount(0)

  expect(decisionRequests).toBe(1)
})



test('Finance Manager rejects a pending exception review', async ({ page }) => {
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
          token: 'playwright-manager-token',
          tokenParsed: { realm_access: { roles: ['finance_approver'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  const pendingApproval = {
    approval_id: 601,
    invoice_id: 'INV-10482',
    proposed_action: 'Review and resolve invoice matching exceptions',
    requested_by: 'finance_analyst_demo',
    status: 'PENDING_APPROVAL',
    decided_by: null,
    decision_reason: null,
    created_at: '2026-11-29T12:00:00Z',
    decided_at: null,
  }

  let decisionRequests = 0
  let decisionRecorded = false

  await page.route('**/api/v1/approvals?*', async (route) => {
    expect(route.request().method()).toBe('GET')
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-manager-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        decisionRecorded
          ? {
              ...pendingApproval,
              status: 'REJECTED',
              decided_by: 'finance_manager_demo',
              decision_reason: 'Invoice price variance exceeds policy tolerance.',
              decided_at: '2026-11-29T13:00:00Z',
            }
          : pendingApproval,
      ]),
    })
  })

  await page.route(
    '**/api/v1/approvals/601/exception-review/decision',
    async (route) => {
      decisionRequests += 1

      expect(route.request().method()).toBe('POST')
      expect(route.request().headers()['authorization']).toBe(
        'Bearer playwright-manager-token',
      )
      expect(route.request().postDataJSON()).toEqual({
        decision_status: 'REJECTED',
        reason: 'Invoice price variance exceeds policy tolerance.',
      })

      decisionRecorded = true

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ...pendingApproval,
          status: 'REJECTED',
          decided_by: 'finance_manager_demo',
          decision_reason: 'Invoice price variance exceeds policy tolerance.',
          decided_at: '2026-11-29T13:00:00Z',
        }),
      })
    },
  )

  await page.route('**/api/v1/**', async (route) => {
    await route.fallback()
  })

  await page.goto('/')

  await page.getByRole('button', { name: 'Approvals' }).click()

  await expect(
    page.getByRole('heading', { name: 'Approval Management' }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', { name: 'Request Invoice Approval' }),
  ).toHaveCount(0)

  await expect(page.getByRole('cell', { name: 'INV-10482' })).toBeVisible()

  await page.getByRole('button', { name: 'Review Exception' }).click()

  await expect(
    page.getByRole('heading', { name: 'Exception Review #601' }),
  ).toBeVisible()

  const rejectButton = page.getByRole('button', { name: 'Reject Review' })

  await expect(rejectButton).toBeDisabled()

  await page.getByRole('textbox', { name: 'Decision Reason' }).fill(
    'Invoice price variance exceeds policy tolerance.',
  )

  await expect(rejectButton).toBeEnabled()
  await rejectButton.click()

  await expect(
    page.getByRole('status').filter({
      hasText: 'Exception review #601 rejected.',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('row', { name: /601.*INV-10482/ }),
  ).toContainText('REJECTED')

  await expect(
    page.getByRole('button', { name: 'Review Exception' }),
  ).toHaveCount(0)

  expect(decisionRequests).toBe(1)
})

test('Finance Analyst cannot access Finance Manager decision controls', async ({ page }) => {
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
          token: 'playwright-analyst-token',
          tokenParsed: { realm_access: { roles: ['finance_analyst'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  let decisionRequests = 0

  await page.route('**/api/v1/approvals?*', async (route) => {
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-analyst-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([{
        approval_id: 601,
        invoice_id: 'INV-10482',
        proposed_action: 'Review and resolve invoice matching exceptions',
        requested_by: 'finance_analyst_demo',
        status: 'PENDING_APPROVAL',
        decided_by: null,
        decision_reason: null,
        created_at: '2026-11-29T12:00:00Z',
        decided_at: null,
      }]),
    })
  })

  await page.route('**/api/v1/approvals/*/exception-review/decision', async (route) => {
    decisionRequests += 1
    await route.fulfill({ status: 403, body: 'Forbidden' })
  })

  await page.route('**/api/v1/**', async (route) => {
    await route.fallback()
  })

  await page.goto('/')
  await page.getByRole('button', { name: 'Approvals' }).click()

  await expect(
    page.getByRole('heading', { name: 'Approval Management' }),
  ).toBeVisible()

  await expect(
    page.getByRole('cell', { name: 'INV-10482' }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', { name: 'Request Invoice Approval' }),
  ).toBeVisible()

  await expect(
    page.getByRole('button', { name: 'Review Exception' }),
  ).toHaveCount(0)

  await expect(
    page.getByRole('button', { name: 'Approve Review' }),
  ).toHaveCount(0)

  await expect(
    page.getByRole('button', { name: 'Reject Review' }),
  ).toHaveCount(0)

  await expect(
    page.getByRole('textbox', { name: 'Decision Reason' }),
  ).toHaveCount(0)

  expect(decisionRequests).toBe(0)
})

test('Finance Manager sees authorization error when decision API returns 403', async ({ page }) => {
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
          token: 'playwright-manager-token',
          tokenParsed: { realm_access: { roles: ['finance_approver'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  let decisionRequests = 0

  await page.route('**/api/v1/approvals?*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([{
        approval_id: 601,
        invoice_id: 'INV-10482',
        proposed_action: 'Review and resolve invoice matching exceptions',
        requested_by: 'finance_analyst_demo',
        status: 'PENDING_APPROVAL',
        decided_by: null,
        decision_reason: null,
        created_at: '2026-11-29T12:00:00Z',
        decided_at: null,
      }]),
    })
  })

  await page.route(
    '**/api/v1/approvals/601/exception-review/decision',
    async (route) => {
      decisionRequests += 1

      expect(route.request().method()).toBe('POST')
      expect(route.request().headers()['authorization']).toBe(
        'Bearer playwright-manager-token',
      )
      expect(route.request().postDataJSON()).toEqual({
        decision_status: 'APPROVED',
        reason: 'Reviewed invoice evidence.',
      })

      await route.fulfill({
        status: 403,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Forbidden' }),
      })
    },
  )

  await page.route('**/api/v1/**', async (route) => {
    await route.fallback()
  })

  await page.goto('/')
  await page.getByRole('button', { name: 'Approvals' }).click()

  await expect(
    page.getByRole('cell', { name: 'INV-10482' }),
  ).toBeVisible()

  await page.getByRole('button', { name: 'Review Exception' }).click()

  await page.getByRole('textbox', { name: 'Decision Reason' }).fill(
    'Reviewed invoice evidence.',
  )

  await page.getByRole('button', { name: 'Approve Review' }).click()

  await expect(
    page.getByRole('alert').filter({
      hasText: 'You are not authorized to make this exception-review decision.',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', { name: 'Exception Review #601' }),
  ).toBeVisible()

  await expect(
    page.getByRole('textbox', { name: 'Decision Reason' }),
  ).toHaveValue('Reviewed invoice evidence.')

  await expect(
    page.getByRole('row', { name: /601.*INV-10482/ }),
  ).toContainText('PENDING APPROVAL')

  await expect(
    page.getByRole('button', { name: 'Approve Review' }),
  ).toBeEnabled()

  await expect(
    page.getByRole('status').filter({ hasText: 'Exception review #601 approved.' }),
  ).toHaveCount(0)

  expect(decisionRequests).toBe(1)
})

test('Finance Manager sees conflict error when decision API returns 409', async ({ page }) => {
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
          token: 'playwright-manager-token',
          tokenParsed: { realm_access: { roles: ['finance_approver'] } },
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  let decisionRequests = 0

  await page.route('**/api/v1/approvals?*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([{
        approval_id: 601,
        invoice_id: 'INV-10482',
        proposed_action: 'Review and resolve invoice matching exceptions',
        requested_by: 'finance_analyst_demo',
        status: 'PENDING_APPROVAL',
        decided_by: null,
        decision_reason: null,
        created_at: '2026-11-29T12:00:00Z',
        decided_at: null,
      }]),
    })
  })

  await page.route(
    '**/api/v1/approvals/601/exception-review/decision',
    async (route) => {
      decisionRequests += 1

      expect(route.request().method()).toBe('POST')
      expect(route.request().headers()['authorization']).toBe(
        'Bearer playwright-manager-token',
      )
      expect(route.request().postDataJSON()).toEqual({
        decision_status: 'APPROVED',
        reason: 'Reviewed invoice evidence.',
      })

      await route.fulfill({
        status: 409,
        contentType: 'application/json',
        body: JSON.stringify({ detail: 'Conflict' }),
      })
    },
  )

  await page.route('**/api/v1/**', async (route) => {
    await route.fallback()
  })

  await page.goto('/')
  await page.getByRole('button', { name: 'Approvals' }).click()

  await expect(
    page.getByRole('cell', { name: 'INV-10482' }),
  ).toBeVisible()

  await page.getByRole('button', { name: 'Review Exception' }).click()

  await page.getByRole('textbox', { name: 'Decision Reason' }).fill(
    'Reviewed invoice evidence.',
  )

  await page.getByRole('button', { name: 'Approve Review' }).click()

  await expect(
    page.getByRole('alert').filter({
      hasText: 'This request cannot be decided. It may already have been reviewed.',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('heading', { name: 'Exception Review #601' }),
  ).toBeVisible()

  await expect(
    page.getByRole('textbox', { name: 'Decision Reason' }),
  ).toHaveValue('Reviewed invoice evidence.')

  await expect(
    page.getByRole('row', { name: /601.*INV-10482/ }),
  ).toContainText('PENDING APPROVAL')

  await expect(
    page.getByRole('button', { name: 'Approve Review' }),
  ).toBeEnabled()

  await expect(
    page.getByRole('status').filter({ hasText: 'Exception review #601 approved.' }),
  ).toHaveCount(0)

  expect(decisionRequests).toBe(1)
})
