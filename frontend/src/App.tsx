
import { useEffect, useState } from 'react'
import Sidebar, { type Page } from './components/Sidebar'
import FinanceDashboard from './pages/FinanceDashboard'
import InvoiceInvestigation from './pages/InvoiceInvestigation'
import InvoicesWorkspace from './pages/InvoicesWorkspace'
import ApprovalsWorkspace from './pages/ApprovalsWorkspace'
import AuditHistoryWorkspace from './pages/AuditHistoryWorkspace'
import keycloak from './auth/keycloak'
import { initializeAuth } from './auth/initializeAuth'

function App() {
  const [activePage, setActivePage] = useState<Page>('Dashboard')
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<string | undefined>(
    undefined,
  )
  const [authenticated, setAuthenticated] = useState(false)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState(false)

  useEffect(() => {
    let active = true

    initializeAuth()
      .then((isAuthenticated) => {
        if (active) {
          setAuthenticated(isAuthenticated)
          setLoading(false)
        }
      })
      .catch(() => {
        if (active) {
          setAuthError(true)
          setLoading(false)
        }
      })

    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <p className="text-slate-600">
          Checking authentication...
        </p>
      </div>
    )
  }

  if (authError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <p role="alert" className="text-red-600">
          Authentication service unavailable. Please refresh the page.
        </p>
      </div>
    )
  }

  if (!authenticated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100">
        <div className="rounded-xl bg-white p-10 text-center shadow-sm">
          <h1 className="text-2xl font-bold text-slate-900">
            Northstar Finance Intelligence
          </h1>

          <p className="mt-3 text-sm text-slate-600">
            Sign in to access your finance workspace.
          </p>

          <button
            type="button"
            onClick={() => {
              void keycloak.login({
                redirectUri: window.location.origin + '/',
              })
            }}
            className="mt-6 rounded-lg bg-blue-600 px-6 py-3 font-medium text-white hover:bg-blue-700"
          >
            Sign in with Keycloak
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-h-screen bg-slate-100">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        onSignOut={() => {
          void keycloak.logout({
            redirectUri: window.location.origin + '/',
          })
        }}
      />

      <main className="min-w-0 flex-1 p-8">
        {activePage === 'Dashboard' ? (
          <FinanceDashboard />
        ) : activePage === 'Invoices' ? (
          <InvoicesWorkspace
            onInvestigate={(invoiceId) => {
              setSelectedInvoiceId(invoiceId)
              setActivePage('AI Investigations')
            }}
          />
        ) : activePage === 'Approvals' ? (
          <ApprovalsWorkspace />
        ) : activePage === 'Audit History' ? (
          <AuditHistoryWorkspace />
        ) : (
          <InvoiceInvestigation
            key={selectedInvoiceId ?? 'manual'}
            selectedInvoiceId={selectedInvoiceId}
          />
        )}
      </main>
    </div>
  )
}

export default App
