import { useEffect, useState, type FormEvent } from 'react'
import {
  fetchAuditHistory,
  type AuditEvent,
} from '../services/auditHistoryApi'

const PAGE_SIZE = 20

export default function AuditHistoryWorkspace() {
  const [events, setEvents] = useState<AuditEvent[]>([])
  const [invoiceInput, setInvoiceInput] = useState('')
  const [invoiceFilter, setInvoiceFilter] = useState('')
  const [page, setPage] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedEventId, setSelectedEventId] = useState<number | null>(null)

  useEffect(() => {
    let active = true

    async function loadHistory() {
      setLoading(true)
      setError(null)

      try {
        const records = await fetchAuditHistory(
          PAGE_SIZE,
          page * PAGE_SIZE,
          invoiceFilter || undefined,
        )

        if (active) {
          setEvents(records)
        }
      } catch (err) {
        if (active) {
          setEvents([])
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to load audit history.',
          )
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    void loadHistory()

    return () => {
      active = false
    }
  }, [page, invoiceFilter])

  function handleFilter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPage(0)
    setSelectedEventId(null)
    setInvoiceFilter(invoiceInput.trim())
  }

  function clearFilter() {
    setInvoiceInput('')
    setInvoiceFilter('')
    setPage(0)
    setSelectedEventId(null)
  }

  function formatDate(value: string) {
    const date = new Date(value)
    return Number.isNaN(date.getTime())
      ? value
      : date.toLocaleString()
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <header>
        <h1 className="text-3xl font-bold text-slate-900">
          Audit History
        </h1>
        <p className="mt-2 text-slate-600">
          Review audit events recorded under your signed-in identity.
        </p>
      </header>

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-900">
          Filter Audit Events
        </h2>

        <form
          onSubmit={handleFilter}
          className="mt-4 flex flex-wrap items-end gap-3"
        >
          <div className="min-w-56 flex-1">
            <label
              htmlFor="audit-invoice-filter"
              className="block text-sm font-medium text-slate-700"
            >
              Invoice ID
            </label>
            <input
              id="audit-invoice-filter"
              value={invoiceInput}
              onChange={(event) => setInvoiceInput(event.target.value)}
              placeholder="e.g. INV-10482"
              maxLength={100}
              className="mt-2 w-full rounded-lg border border-slate-300 p-3"
            />
          </div>

          <button
            type="submit"
            className="rounded-lg bg-blue-600 px-5 py-3 font-medium text-white hover:bg-blue-700"
          >
            Apply Filter
          </button>

          <button
            type="button"
            onClick={clearFilter}
            className="rounded-lg border border-slate-300 px-5 py-3 font-medium text-slate-700 hover:bg-slate-50"
          >
            Clear
          </button>
        </form>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 p-6">
          <h2 className="text-xl font-semibold text-slate-900">
            My Audit Events
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Showing up to {PAGE_SIZE} events per page.
          </p>
        </div>

        {loading ? (
          <p role="status" className="p-6 text-slate-600">
            Loading audit history...
          </p>
        ) : error ? (
          <p role="alert" className="p-6 text-red-600">
            {error}
          </p>
        ) : events.length === 0 ? (
          <p className="p-6 text-slate-600">
            No audit events found for this selection.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-4">Event ID</th>
                  <th className="p-4">Invoice</th>
                  <th className="p-4">Event Type</th>
                  <th className="p-4">Actor Type</th>
                  <th className="p-4">Timestamp</th>
                  <th className="p-4">Details</th>
                </tr>
              </thead>
              <tbody>
                {events.map((event) => (
                  <tr
                    key={event.event_id}
                    className="border-t border-slate-100"
                  >
                    <td className="p-4">{event.event_id}</td>
                    <td className="p-4 font-medium">
                      {event.invoice_id}
                    </td>
                    <td className="p-4">
                      {event.event_type.replaceAll('_', ' ')}
                    </td>
                    <td className="p-4">{event.actor_type}</td>
                    <td className="p-4">
                      {formatDate(event.created_at)}
                    </td>
                    <td className="p-4">
                      <button
                        type="button"
                        aria-expanded={selectedEventId === event.event_id}
                        onClick={() =>
                          setSelectedEventId(
                            selectedEventId === event.event_id
                              ? null
                              : event.event_id,
                          )
                        }
                        className="font-medium text-blue-600 hover:underline"
                      >
                        {selectedEventId === event.event_id
                          ? 'Hide'
                          : 'View'}
                      </button>

                      {selectedEventId === event.event_id && (
                        <div className="mt-3 max-w-md space-y-2 rounded-lg bg-slate-50 p-3 text-xs">
                          <p className="break-all">
                            <strong>Actor ID:</strong> {event.actor_id}
                          </p>
                          <p className="break-all">
                            <strong>Request ID:</strong>{' '}
                            {event.request_id ?? 'Not recorded'}
                          </p>
                          <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words">
                            {JSON.stringify(event.event_data, null, 2)}
                          </pre>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-slate-200 p-5">
          <button
            type="button"
            disabled={loading || page === 0}
            onClick={() => {
              setSelectedEventId(null)
              setPage((current) => Math.max(0, current - 1))
            }}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm disabled:opacity-40"
          >
            Previous
          </button>

          <span className="text-sm text-slate-600">
            Page {page + 1}
          </span>

          <button
            type="button"
            disabled={loading || error !== null || events.length < PAGE_SIZE}
            onClick={() => {
              setSelectedEventId(null)
              setPage((current) => current + 1)
            }}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </section>
    </div>
  )
}
