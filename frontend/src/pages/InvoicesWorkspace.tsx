import { useEffect, useState } from 'react'
import {
  FileText,
  RefreshCw,
  Search,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'

import {
  fetchInvoices,
  type Invoice,
} from '../services/invoiceListApi'

type InvoicesWorkspaceProps = {
  onInvestigate: (invoiceId: string) => void
}

const PAGE_SIZE = 20

function formatAmount(amount: string, currency: string): string {
  const value = Number(amount)

  if (!Number.isFinite(value)) {
    return `${amount} ${currency}`
  }

  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
    }).format(value)
  } catch {
    return `${amount} ${currency}`
  }
}

export default function InvoicesWorkspace({
  onInvestigate,
}: InvoicesWorkspaceProps) {
  const [invoices, setInvoices] = useState<Invoice[]>([])
  const [total, setTotal] = useState(0)
  const [offset, setOffset] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false

    const loadInvoices = async () => {
      setLoading(true)
      setError(null)

      try {
        const result = await fetchInvoices(PAGE_SIZE, offset)

        if (cancelled) return

        setInvoices(result.items)
        setTotal(result.total)
      } catch (err) {
        if (cancelled) return

        setInvoices([])
        setTotal(0)
        setError(
          err instanceof Error
            ? err.message
            : 'Unable to load invoices.',
        )
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    queueMicrotask(() => {
      if (!cancelled) {
        void loadInvoices()
      }
    })

    return () => {
      cancelled = true
    }
  }, [offset, refreshKey])

  const filteredInvoices = invoices.filter((invoice) => {
    const query = search.trim().toLowerCase()

    if (!query) return true

    return [
      invoice.invoice_id,
      invoice.supplier_id,
      invoice.supplier_invoice_number,
      invoice.po_id,
      invoice.erp_invoice_status,
    ].some((value) => value.toLowerCase().includes(query))
  })

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="mb-2 flex items-center gap-2 text-sm font-medium text-blue-600">
            <FileText size={17} />
            Finance Operations
          </div>

          <h1 className="text-3xl font-bold text-slate-900">
            Invoices
          </h1>

          <p className="mt-2 text-sm text-slate-600">
            Review supplier invoices and open an AI investigation.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setRefreshKey((value) => value + 1)}
          disabled={loading}
          className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 p-5">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Supplier Invoice Register
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              {loading
                ? 'Loading invoices...'
                : `${total} invoice${total === 1 ? '' : 's'} in the database`}
            </p>
          </div>

          <div className="relative w-full max-w-xs">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search current page..."
              aria-label="Search invoices on current page"
              className="w-full rounded-lg border border-slate-200 py-2.5 pl-10 pr-3 text-sm outline-none focus:border-blue-500"
            />
          </div>
        </div>

        {error ? (
          <div role="alert" className="p-8 text-center">
            <p className="font-medium text-red-600">{error}</p>

            <button
              type="button"
              onClick={() => setRefreshKey((value) => value + 1)}
              className="mt-4 text-sm font-medium text-blue-600 hover:underline"
            >
              Try again
            </button>
          </div>
        ) : loading ? (
          <div role="status" className="p-12 text-center text-slate-500">
            Loading invoice records...
          </div>
        ) : filteredInvoices.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            {search
              ? 'No matching invoices on this page.'
              : 'No invoices found.'}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-4">Invoice</th>
                  <th className="px-5 py-4">Supplier</th>
                  <th className="px-5 py-4">Invoice Date</th>
                  <th className="px-5 py-4">Due Date</th>
                  <th className="px-5 py-4 text-right">Amount</th>
                  <th className="px-5 py-4">ERP Status</th>
                  <th className="px-5 py-4 text-right">Action</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {filteredInvoices.map((invoice) => (
                  <tr
                    key={invoice.invoice_id}
                    className="hover:bg-slate-50"
                  >
                    <td className="px-5 py-4">
                      <p className="font-semibold text-slate-900">
                        {invoice.invoice_id}
                      </p>

                      <p className="mt-1 text-xs text-slate-500">
                        {invoice.supplier_invoice_number}
                      </p>
                    </td>

                    <td className="px-5 py-4">
                      <p className="font-medium text-slate-700">
                        {invoice.supplier_id}
                      </p>

                      <p className="mt-1 text-xs text-slate-500">
                        {invoice.po_id}
                      </p>
                    </td>

                    <td className="px-5 py-4 text-slate-600">
                      {invoice.invoice_date}
                    </td>

                    <td className="px-5 py-4 text-slate-600">
                      {invoice.due_date}
                    </td>

                    <td className="px-5 py-4 text-right font-semibold text-slate-900">
                      {formatAmount(
                        invoice.total_amount,
                        invoice.currency_code,
                      )}
                    </td>

                    <td className="px-5 py-4">
                      <span className="inline-flex rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
                        {invoice.erp_invoice_status}
                      </span>
                    </td>

                    <td className="px-5 py-4 text-right">
                      <button
                        type="button"
                        onClick={() => onInvestigate(invoice.invoice_id)}
                        className="inline-flex items-center gap-1.5 font-medium text-blue-600 hover:text-blue-800"
                        aria-label={`Investigate ${invoice.invoice_id}`}
                      >
                        Investigate
                        <ArrowRight size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-5 py-4">
          <p className="text-sm text-slate-500">
            {total === 0
              ? 'No records to display'
              : `Showing ${offset + 1}–${Math.min(
                  offset + invoices.length,
                  total,
                )} of ${total}`}
          </p>

          <div className="flex gap-2">
            <button
              type="button"
              disabled={loading || offset === 0}
              onClick={() =>
                setOffset((value) => Math.max(0, value - PAGE_SIZE))
              }
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
              aria-label="Previous invoice page"
            >
              <ChevronLeft size={18} />
            </button>

            <button
              type="button"
              disabled={loading || offset + PAGE_SIZE >= total}
              onClick={() => setOffset((value) => value + PAGE_SIZE)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
              aria-label="Next invoice page"
            >
              <ChevronRight size={18} />
            </button>
          </div>
        </div>
      </div>

      <p className="text-xs text-slate-500">
        ERP status reflects the source invoice record. Matching results are
        determined separately during invoice evaluation and investigation.
      </p>
    </div>
  )
}
