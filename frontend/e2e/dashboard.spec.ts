import { test, expect } from '@playwright/test'

test('authenticated user sees finance dashboard metrics', async ({ page }) => {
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
        const keycloak = {
          authenticated: true,
          token: 'playwright-test-token',
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
        export default keycloak
      `,
    })
  })

  await page.route('**/api/v1/invoices?*', async (route) => {
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-test-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [],
        total: 25,
        limit: 1,
        offset: 0,
      }),
    })
  })

  await page.route('**/api/v1/dashboard/metrics', async (route) => {
    expect(route.request().headers()['authorization']).toBe(
      'Bearer playwright-test-token',
    )

    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        blocked_invoices: 5,
        ai_investigations: 12,
        pending_approvals: 3,
      }),
    })
  })

  await page.goto('/')

  await expect(
    page.getByRole('heading', { name: 'Finance Overview' }),
  ).toBeVisible()

  const expectedMetrics = [
    ['Total Invoices', '25'],
    ['Blocked Invoices', '5'],
    ['AI Investigations', '12'],
    ['Pending Approvals', '3'],
  ]

  for (const [label, value] of expectedMetrics) {
    const card = page.locator('article').filter({
      hasText: label,
    })

    await expect(card.locator('p.text-2xl')).toHaveText(value)
  }

  await expect(page.getByRole('status')).toContainText(
    'Connected — authenticated finance APIs',
  )
})

test('dashboard handles unavailable finance APIs', async ({ page }) => {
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
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  await page.route('**/api/v1/invoices?*', async (route) => {
    await route.fulfill({ status: 503, body: 'Service unavailable' })
  })

  await page.route('**/api/v1/dashboard/metrics', async (route) => {
    await route.fulfill({ status: 503, body: 'Service unavailable' })
  })

  await page.goto('/')

  await expect(
    page.getByRole('heading', { name: 'Finance Overview' }),
  ).toBeVisible()

  const cards = page.locator('article')

  await expect(cards).toHaveCount(4)

  for (const card of await cards.all()) {
    await expect(card.locator('p.text-2xl')).toHaveText('Unavailable')
  }

  await expect(page.getByRole('status')).toContainText(
    'Connection issue — check finance services',
  )
})

test('dashboard handles expired sessions without displaying financial metrics', async ({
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
          token: 'expired-playwright-token',
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  await page.route('**/api/v1/invoices?*', async (route) => {
    await route.fulfill({ status: 401, body: 'Unauthorized' })
  })

  await page.route('**/api/v1/dashboard/metrics', async (route) => {
    await route.fulfill({ status: 401, body: 'Unauthorized' })
  })

  await page.goto('/')

  await expect(
    page.getByRole('heading', { name: 'Finance Overview' }),
  ).toBeVisible()

  const cards = page.locator('article')

  await expect(cards).toHaveCount(4)

  for (const card of await cards.all()) {
    await expect(card.locator('p.text-2xl')).toHaveText('Unavailable')
  }

  await expect(page.getByRole('status')).toContainText(
    'Connection issue — check finance services',
  )
})

test('dashboard handles permission denied responses', async ({ page }) => {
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
          token: 'restricted-playwright-token',
          updateToken: async () => false,
          login: async () => {},
          logout: async () => {},
        }
      `,
    })
  })

  await page.route('**/api/v1/invoices?*', async (route) => {
    await route.fulfill({ status: 403, body: 'Forbidden' })
  })

  await page.route('**/api/v1/dashboard/metrics', async (route) => {
    await route.fulfill({ status: 403, body: 'Forbidden' })
  })

  await page.goto('/')

  await expect(
    page.getByRole('heading', { name: 'Finance Overview' }),
  ).toBeVisible()

  const cards = page.locator('article')

  await expect(cards).toHaveCount(4)

  for (const card of await cards.all()) {
    await expect(card.locator('p.text-2xl')).toHaveText('Unavailable')
  }

  await expect(page.getByRole('status')).toContainText(
    'Connection issue — check finance services',
  )
})
