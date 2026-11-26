
import { useEffect, useState } from 'react'
import { fetchInvoices } from '../services/invoiceListApi'
import { fetchDashboardMetrics } from '../services/dashboardMetricsApi'

import {
  FileText,
  AlertTriangle,
  BrainCircuit,
  ClipboardCheck,
  Database,
} from 'lucide-react'

const dashboardItems = [
  {
    title: 'Total Invoices',
    icon: FileText,
    description: 'Invoice records from the finance database',
  },
  {
    title: 'Blocked Invoices',
    icon: AlertTriangle,
    description: 'Invoices requiring investigation',
  },
  {
    title: 'AI Investigations',
    icon: BrainCircuit,
    description: 'AI-assisted invoice investigations',
  },
  {
    title: 'Pending Approvals',
    icon: ClipboardCheck,
    description: 'Items awaiting authorized review',
  },
]

export default function FinanceDashboard() {
  const [totalInvoices, setTotalInvoices] = useState<number | null>(null)
  const [invoiceLoading, setInvoiceLoading] = useState(true)
  const [invoiceError, setInvoiceError] = useState<string | null>(null)
  const [blockedInvoices, setBlockedInvoices] = useState<number | null>(null)
  const [aiInvestigations, setAiInvestigations] = useState<number | null>(null)
  const [pendingApprovals, setPendingApprovals] = useState<number | null>(null)
  const [blockedLoading, setBlockedLoading] = useState(true)
  const [blockedError, setBlockedError] = useState<string | null>(null)

  useEffect(() => {
    let active = true

    async function loadInvoiceCount() {
      try {
        const response = await fetchInvoices(1, 0)

        if (active) {
          setTotalInvoices(response.total)
          setInvoiceError(null)
        }
      } catch (error) {
        if (active) {
          setInvoiceError(
            error instanceof Error
              ? error.message
              : 'Unable to load invoice count.',
          )
        }
      } finally {
        if (active) {
          setInvoiceLoading(false)
        }
      }
    }

    void loadInvoiceCount()

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true

    async function loadBlockedInvoices() {
      try {
        const response = await fetchDashboardMetrics()

        if (active) {
          setBlockedInvoices(response.blocked_invoices)
          setAiInvestigations(response.ai_investigations)
          setPendingApprovals(response.pending_approvals)
          setBlockedError(null)
        }
      } catch (error) {
        if (active) {
          setBlockedError(
            error instanceof Error
              ? error.message
              : 'Unable to load blocked invoice count.',
          )
        }
      } finally {
        if (active) {
          setBlockedLoading(false)
        }
      }
    }

    void loadBlockedInvoices()

    return () => {
      active = false
    }
  }, [])



  return (
    <div className="space-y-8">
      <header>
        <p className="text-sm font-medium text-blue-600">
          Northstar Global Manufacturing
        </p>
        <h1 className="mt-2 text-3xl font-bold text-slate-900">
          Finance Overview
        </h1>
        <p className="mt-2 text-slate-500">
          Monitor invoices, investigate exceptions, and review
          AI-assisted finance workflows.
        </p>
      </header>

      <section className="grid gap-5 md:grid-cols-2 xl:grid-cols-4">
        {dashboardItems.map(({ title, icon: Icon, description }) => (
          <article
            key={title}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="mb-5 flex items-center justify-between">
              <span className="text-sm font-medium text-slate-600">
                {title}
              </span>
              <Icon className="text-blue-600" size={22} />
            </div>

            <p className="text-2xl font-bold text-slate-900">
              {title === 'Total Invoices'
                ? invoiceLoading
                  ? 'Loading...'
                  : invoiceError
                    ? 'Unavailable'
                    : totalInvoices ?? '—'
                : title === 'Blocked Invoices'
                  ? blockedLoading
                    ? 'Loading...'
                    : blockedError
                      ? 'Unavailable'
                      : blockedInvoices ?? '—'
                  : title === 'AI Investigations'
                    ? blockedLoading
                      ? 'Loading...'
                      : blockedError
                        ? 'Unavailable'
                        : aiInvestigations ?? '—'
                    : title === 'Pending Approvals'
                      ? blockedLoading
                        ? 'Loading...'
                        : blockedError
                          ? 'Unavailable'
                          : pendingApprovals ?? '—'
                      : '—'}
            </p>

            <p className="mt-3 text-xs text-slate-500">
              {description}
            </p>
          </article>
        ))}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-3">
          <Database className="text-blue-600" size={24} />
          <h2 className="text-lg font-semibold text-slate-900">
            Finance Data Connection
          </h2>
        </div>

        <p className="mt-4 text-sm text-slate-600">
          Dashboard metrics are retrieved from authenticated finance APIs
          using role-based access controls.
        </p>

        <div
          role="status"
          className={`mt-5 rounded-lg p-4 text-sm ${
            invoiceLoading || blockedLoading
              ? 'bg-blue-50 text-blue-800'
              : invoiceError || blockedError
                ? 'bg-amber-50 text-amber-800'
                : 'bg-green-50 text-green-800'
          }`}
        >
          {invoiceLoading || blockedLoading
            ? 'Connection status: Connecting to finance services...'
            : invoiceError || blockedError
              ? 'Connection status: Connection issue — check finance services'
              : 'Connection status: Connected — authenticated finance APIs'}
        </div>
      </section>
    </div>
  )
}
