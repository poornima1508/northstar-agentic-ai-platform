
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
              —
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
          Dashboard metrics are not available yet. Secure backend
          integration will connect this page to authorized finance APIs.
        </p>

        <div className="mt-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-800">
          Connection status: Not configured
        </div>
      </section>
    </div>
  )
}
