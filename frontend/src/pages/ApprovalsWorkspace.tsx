
import { useEffect, useState, type FormEvent } from 'react'
import keycloak from '../auth/keycloak'

import {
  createApproval,
  fetchApprovals,
  recordExceptionReviewDecision,
  type ApprovalRequest,
} from '../services/approvalApi'

export default function ApprovalsWorkspace() {
  const realmRoles = keycloak.tokenParsed?.realm_access?.roles
  const canApproveExceptionReview =
    Array.isArray(realmRoles) &&
    realmRoles.includes('finance_approver')

  const canCreateApproval =
    Array.isArray(realmRoles) &&
    realmRoles.includes('finance_analyst')


  const [approvals, setApprovals] = useState<ApprovalRequest[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [invoiceId, setInvoiceId] = useState('INV-10482')
  const [proposedAction, setProposedAction] = useState(
    'Review and resolve invoice matching exceptions',
  )
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [selectedApprovalId, setSelectedApprovalId] = useState<number | null>(null)
  const [decisionReason, setDecisionReason] = useState('')
  const [decisionSubmitting, setDecisionSubmitting] = useState(false)
  const [decisionError, setDecisionError] = useState<string | null>(null)
  const [decisionSuccess, setDecisionSuccess] = useState<string | null>(null)



  useEffect(() => {
    let active = true

    async function load() {
      try {
        const records = await fetchApprovals()
        if (active) setApprovals(records)
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : 'Unable to load approval requests.',
          )
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    void load()

    return () => {
      active = false
    }
  }, [])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return

    setSubmitting(true)
    setSubmitError(null)
    setSuccess(null)

    try {
      const created = await createApproval(invoiceId, proposedAction)

      setSuccess(
        `Approval request #${created.approval_id} created successfully.`,
      )

      setError(null)
      setLoading(true)

      try {
        const records = await fetchApprovals()
        setApprovals(records)
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Approval created, but the list could not be refreshed.',
        )
      } finally {
        setLoading(false)
      }
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : 'Unable to create approval request.',
      )
    } finally {
      setSubmitting(false)
    }
  }


  async function handleDecision(
    approvalId: number,
    decisionStatus: 'APPROVED' | 'REJECTED',
  ) {
    if (!canApproveExceptionReview || decisionSubmitting) return
    if (selectedApprovalId !== approvalId) return

    const approval = approvals.find(
      (item) => item.approval_id === approvalId,
    )

    if (!approval || approval.status !== 'PENDING_APPROVAL') {
      setDecisionError('This approval is no longer pending.')
      return
    }

    const reason = decisionReason.trim()

    if (!reason || reason.length > 2000) {
      setDecisionError(
        'Enter a decision reason between 1 and 2000 characters.',
      )
      return
    }

    setDecisionSubmitting(true)
    setDecisionError(null)
    setDecisionSuccess(null)

    try {
      await recordExceptionReviewDecision(
        approvalId,
        decisionStatus,
        reason,
      )

      setDecisionSuccess(
        `Exception review #${approvalId} ${decisionStatus.toLowerCase()}.`,
      )
      setSelectedApprovalId(null)
      setDecisionReason('')

      try {
        const records = await fetchApprovals()
        setApprovals(records)
        setError(null)
      } catch (err) {
        setError(
          err instanceof Error
            ? err.message
            : 'Decision recorded, but approvals could not be refreshed.',
        )
      }
    } catch (err) {
      setDecisionError(
        err instanceof Error
          ? err.message
          : 'Unable to record the exception-review decision.',
      )
    } finally {
      setDecisionSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">
          Approval Management
        </h1>
        <p className="mt-2 text-slate-600">
          Submit and review invoice approval requests.
        </p>
      </div>

      {canCreateApproval && (
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-900">
          Request Invoice Approval
        </h2>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label
              htmlFor="invoice-id"
              className="block text-sm font-medium text-slate-700"
            >
              Invoice ID
            </label>
            <input
              id="invoice-id"
              type="text"
              value={invoiceId}
              onChange={(event) => setInvoiceId(event.target.value)}
              required
              maxLength={30}
              className="mt-2 w-full rounded-lg border border-slate-300 p-3"
            />
          </div>

          <div>
            <label
              htmlFor="proposed-action"
              className="block text-sm font-medium text-slate-700"
            >
              Proposed Action
            </label>
            <textarea
              id="proposed-action"
              value={proposedAction}
              onChange={(event) => setProposedAction(event.target.value)}
              required
              maxLength={100}
              rows={3}
              className="mt-2 w-full rounded-lg border border-slate-300 p-3"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-blue-600 px-5 py-3 font-medium text-white disabled:opacity-50"
          >
            {submitting ? 'Submitting...' : 'Submit Approval Request'}
          </button>
        </form>

        {submitError && (
          <p role="alert" className="mt-4 text-sm text-red-600">
            {submitError}
          </p>
        )}

        {success && (
          <p role="status" className="mt-4 text-sm text-green-700">
            {success}
          </p>
        )}
      </div>
      )}

      {canApproveExceptionReview && selectedApprovalId !== null && (
        <section className="rounded-xl border border-blue-200 bg-white p-6 shadow-sm">
          <h2 className="text-xl font-semibold text-slate-900">
            Exception Review #{selectedApprovalId}
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            This decision records a review outcome only. It does not
            authorize payment or release an invoice.
          </p>

          <label
            htmlFor="decision-reason"
            className="mt-5 block text-sm font-medium text-slate-700"
          >
            Decision Reason
          </label>
          <textarea
            id="decision-reason"
            value={decisionReason}
            onChange={(event) => setDecisionReason(event.target.value)}
            maxLength={2000}
            rows={4}
            disabled={decisionSubmitting}
            className="mt-2 w-full rounded-lg border border-slate-300 p-3"
            placeholder="Explain the evidence supporting your decision."
          />

          {decisionError && (
            <p role="alert" className="mt-3 text-sm text-red-600">
              {decisionError}
            </p>
          )}

          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              disabled={decisionSubmitting || !decisionReason.trim()}
              onClick={() => void handleDecision(selectedApprovalId, 'APPROVED')}
              className="rounded-lg bg-green-700 px-5 py-3 font-medium text-white disabled:opacity-50"
            >
              {decisionSubmitting ? 'Submitting...' : 'Approve Review'}
            </button>
            <button
              type="button"
              disabled={decisionSubmitting || !decisionReason.trim()}
              onClick={() => void handleDecision(selectedApprovalId, 'REJECTED')}
              className="rounded-lg bg-red-700 px-5 py-3 font-medium text-white disabled:opacity-50"
            >
              {decisionSubmitting ? 'Submitting...' : 'Reject Review'}
            </button>
            <button
              type="button"
              disabled={decisionSubmitting}
              onClick={() => {
                setSelectedApprovalId(null)
                setDecisionReason('')
                setDecisionError(null)
              }}
              className="rounded-lg border border-slate-300 px-5 py-3"
            >
              Cancel
            </button>
          </div>
        </section>
      )}

      {decisionSuccess && (
        <p role="status" className="text-sm text-green-700">
          {decisionSuccess}
        </p>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-xl font-semibold text-slate-900">
          Invoice Approval Requests
        </h2>

        {loading && (
          <p className="mt-6 text-sm text-slate-500">
            Loading approval requests...
          </p>
        )}

        {error && (
          <p role="alert" className="mt-6 text-sm text-red-600">
            {error}
          </p>
        )}

        {!loading && !error && approvals.length === 0 && (
          <p className="mt-6 text-sm text-slate-500">
            No approval requests found.
          </p>
        )}

        {!loading && !error && approvals.length > 0 && (
          <div className="mt-6 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-slate-50 text-slate-600">
                <tr>
                  <th className="p-3">Approval ID</th>
                  <th className="p-3">Invoice</th>
                  <th className="p-3">Proposed Action</th>
                  <th className="p-3">Requested By</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Created</th>
                  {canApproveExceptionReview && (
                    <th className="p-3">Review</th>
                  )}
                </tr>
              </thead>

              <tbody>
                {approvals.map((approval) => (
                  <tr
                    key={approval.approval_id}
                    className="border-b border-slate-100"
                  >
                    <td className="p-3">{approval.approval_id}</td>
                    <td className="p-3">{approval.invoice_id}</td>
                    <td className="p-3">{approval.proposed_action}</td>
                    <td className="p-3">{approval.requested_by}</td>
                    <td className="p-3">
                      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700">
                        {approval.status.replaceAll('_', ' ')}
                      </span>
                    </td>
                    <td className="p-3">
                      {new Date(approval.created_at).toLocaleString()}
                    </td>
                    {canApproveExceptionReview && (
                      <td className="p-3">
                        {approval.status === 'PENDING_APPROVAL' && (
                          <button
                            type="button"
                            disabled={decisionSubmitting}
                            onClick={() => {
                              setSelectedApprovalId(approval.approval_id)
                              setDecisionReason('')
                              setDecisionError(null)
                              setDecisionSuccess(null)
                            }}
                            className="rounded-lg border border-blue-600 px-3 py-2 text-blue-700 disabled:opacity-50"
                          >
                            Review Exception
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
