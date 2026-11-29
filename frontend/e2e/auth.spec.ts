import { test, expect } from '@playwright/test'

test('unauthenticated user sees Northstar sign-in screen', async ({
  page,
}) => {
  await page.route('**/src/auth/initializeAuth.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: `
        export function initializeAuth() {
          return Promise.resolve(false)
        }
      `,
    })
  })

  await page.goto('/')

  await expect(
    page.getByRole('heading', {
      name: 'Northstar Finance Intelligence',
    }),
  ).toBeVisible()

  await expect(
    page.getByRole('button', {
      name: 'Sign in with Keycloak',
    }),
  ).toBeVisible()

  await expect(
    page.getByText('Sign in to access your finance workspace.'),
  ).toBeVisible()
})

test('authentication failure displays an accessible error', async ({
  page,
}) => {
  await page.route('**/src/auth/initializeAuth.ts*', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'text/javascript',
      body: `
        export function initializeAuth() {
          return Promise.reject(new Error('Authentication unavailable'))
        }
      `,
    })
  })

  await page.goto('/')

  await expect(page.getByRole('alert')).toContainText(
    'Authentication service unavailable',
  )

  await expect(
    page.getByRole('button', {
      name: 'Sign in with Keycloak',
    }),
  ).toHaveCount(0)
})
