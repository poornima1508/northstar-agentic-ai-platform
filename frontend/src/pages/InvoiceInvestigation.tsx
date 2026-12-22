import { useState } from 'react'
import {
  Search,
  BrainCircuit,
  FileText,
  ShieldCheck,
  AlertCircle,
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import keycloak from '../auth/keycloak'
import { createApproval } from '../services/approvalApi'
import { investigateInvoice } from '../services/investigationApi'
import type { InvestigationResponse } from '../types/investigation'
type InvoiceInvestigationProps = {
  selectedInvoiceId?: string
}
export default function InvoiceInvestigation({
  selectedInvoiceId,
}: InvoiceInvestigationProps) {
  const [invoiceId, setInvoiceId] = useState(
    selectedInvoiceId ?? 'INV-10482'
  )
  const [investigation, setInvestigation] =
    useState<InvestigationResponse | null>(null)
  const [isInvestigating, setIsInvestigating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const realmRoles = keycloak.tokenParsed?.realm_access?.roles
  const canRequestReview =
    Array.isArray(realmRoles) &&
    realmRoles.includes('finance_analyst')
  const [reviewSubmitting, setReviewSubmitting] = useState(false)
  const [reviewError, setReviewError] = useState<string | null>(null)
  const [reviewSuccess, setReviewSuccess] = useState<string | null>(null)


  async function handleRequestReview() {
    if (
      !canRequestReview ||
      reviewSubmitting ||
      reviewSuccess ||
      !investigation ||
      investigation.compliance_summary.evaluation_status !== 'BLOCKED' ||
      !investigation.compliance_summary.requires_human_review
    ) {
      return
    }
    setReviewSubmitting(true)
    setReviewError(null)
    try {
      const created = await createApproval(
        investigation.invoice_id,
        'Review and resolve invoice matching exceptions',
      )
      setReviewSuccess(
        `Approval request #${created.approval_id} created successfully.`,
      )
    } catch (err) {
      setReviewError(
        err instanceof Error
          ? err.message
          : 'Unable to request exception review.',
      )
    } finally {
      setReviewSubmitting(false)
    }
  }
  async function handleInvestigation() {
    if (isInvestigating || reviewSubmitting) return
    setIsInvestigating(true)
    setError(null)
    setInvestigation(null)
    setReviewError(null)
    setReviewSuccess(null)
    try {
      const result = await investigateInvoice(invoiceId)
      setInvestigation(result)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'An unexpected error occurred.',
      )
    } finally {
      setIsInvestigating(false)
    }
  }
  return (
    <div className="space-y-8">
      {/* Page Header */}
      <header>
        <p className="text-sm font-medium text-blue-600">
          Northstar Global Manufacturing
        </p>
        <h1 className="mt-2 text-3xl font-bold text-slate-900">
          AI Invoice Investigation
        </h1>
        <p className="mt-2 text-slate-500">
          Investigate blocked invoices using financial evidence
          and AI-assisted explanations.
        </p>
      </header>
      {/* Invoice Selection */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-5 flex items-center gap-3">
          <FileText className="text-blue-600" size={24} />
          <h2 className="text-lg font-semibold text-slate-900">
            Select Invoice
          </h2>
        </div>
        <label
          htmlFor="invoice-id"
          className="mb-2 block text-sm font-medium text-slate-700"
        >
          Invoice ID
        </label>
        <div className="flex flex-wrap gap-3">
          <input
            id="invoice-id"
            type="text"
            value={invoiceId}
            onChange={(event) => {
              setInvoiceId(event.target.value)
              setInvestigation(null)
              setError(null)
              setReviewError(null)
              setReviewSuccess(null)
            }}
            placeholder="Enter invoice ID"
            disabled={isInvestigating || reviewSubmitting}
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-4 py-3 text-sm text-slate-900 outline-none focus:border-blue-500 disabled:bg-slate-100"
          />
          <button
            type="button"
            onClick={() => void handleInvestigation()}
            disabled={isInvestigating || !invoiceId.trim()}
            className="flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Search size={18} />
            {isInvestigating
              ? 'Investigating...'
              : 'Investigate Invoice'}
          </button>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Example invoice: INV-10482. Investigations use
          authenticated, read-only finance tools.
        </p>
        {isInvestigating && (
          <p
            role="status"
            className="mt-4 rounded-lg bg-blue-50 p-4 text-sm text-blue-800"
          >
            Retrieving financial evidence and generating
            the AI investigation...
          </p>
        )}
        {error && (
          <p
            role="alert"
            className="mt-4 rounded-lg bg-red-50 p-4 text-sm text-red-700"
          >
            {error}
          </p>
        )}
        {investigation && (
          <p
            role="status"
            className="mt-4 rounded-lg bg-green-50 p-4 text-sm text-green-800"
          >
            Investigation completed for {investigation.invoice_id}.
            {' '}Audit event ID: {investigation.audit_event_id}
          </p>
        )}
      </section>
      {/* Investigation Results */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Financial Evidence */}
        <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-5 flex items-center gap-3">
            <AlertCircle className="text-amber-600" size={23} />
            <h2 className="text-lg font-semibold text-slate-900">
              Financial Evidence
            </h2>
          </div>
          {investigation ? (
            <div className="space-y-5">
              {/* Invoice Overview */}
              <div className="grid grid-cols-2 gap-4 rounded-lg bg-slate-50 p-4">
                <div>
                  <p className="text-xs text-slate-500">
                    Invoice ID
                  </p>
                  <p className="mt-1 font-semibold text-slate-900">
                    {investigation.evaluation.invoice_id}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">
                    ERP Status
                  </p>
                  <p className="mt-1 font-semibold text-slate-900">
                    {investigation.evaluation.erp_invoice_status}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">
                    Matching Status
                  </p>
                  <p
                    className={`mt-1 font-semibold ${
                      investigation.evaluation.evaluation_status === 'BLOCKED'
                        ? 'text-red-600'
                        : 'text-green-600'
                    }`}
                  >
                    {investigation.evaluation.evaluation_status}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-slate-500">
                    Invoice Lines
                  </p>
                  <p className="mt-1 font-semibold text-slate-900">
                    {investigation.evaluation.line_count}
                  </p>
                </div>
              </div>
              {/* Line-Level Evidence */}
              {investigation.evaluation.lines.map((line) => (
                <div
                  key={line.invoice_line_id}
                  className="space-y-4 rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold text-slate-900">
                        {line.item_description}
                      </p>
                      <p className="mt-1 text-xs text-slate-500">
                        Line ID: {line.invoice_line_id}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        line.status === 'BLOCKED'
                          ? 'bg-red-100 text-red-700'
                          : 'bg-green-100 text-green-700'
                      }`}
                    >
                      {line.status}
                    </span>
                  </div>
                  {/* Price Comparison */}
                  <div className="border-t border-slate-100 pt-3">
                    <h3 className="mb-3 text-sm font-semibold text-slate-800">
                      Price Comparison
                    </h3>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <p className="text-slate-500">
                          PO Unit Price
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.price_check.po_unit_price}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Invoice Unit Price
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.price_check.invoice_unit_price}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Price Difference
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.price_check.price_difference}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Price Variance
                        </p>
                        <p
                          className={`font-semibold ${
                            line.price_check.exceeds_tolerance
                              ? 'text-red-600'
                              : 'text-green-600'
                          }`}
                        >
                          {line.price_check.variance_percent === null
                            ? 'N/A (free item)'
                            : `${line.price_check.variance_percent}%`}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Allowed Tolerance
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.price_check.tolerance_percent}%
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Price Check
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.price_check.status}
                        </p>
                      </div>
                    </div>
                  </div>
                  {/* Quantity Comparison */}
                  <div className="border-t border-slate-100 pt-3">
                    <h3 className="mb-3 text-sm font-semibold text-slate-800">
                      Quantity Comparison
                    </h3>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div>
                        <p className="text-slate-500">
                          Ordered Quantity
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.po_quantity}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Received Quantity
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.received_quantity}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Invoiced Quantity
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.invoiced_quantity}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Billed on Other Invoices
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.other_invoiced_quantity ?? 0}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Missing Receipt Quantity
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.missing_receipt_quantity}
                        </p>
                      </div>
                      <div>
                        <p className="text-slate-500">
                          Quantity Check
                        </p>
                        <p className="font-medium text-slate-900">
                          {line.quantity_check.status}
                        </p>
                      </div>
                    </div>
                  </div>
                  {/* Exceptions */}
                  {line.exceptions.length > 0 && (
                    <div className="rounded-lg bg-amber-50 p-3">
                      <p className="text-xs font-semibold text-amber-800">
                        Detected Exceptions
                      </p>
                      <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-amber-900">
                        {line.exceptions.map((exception) => (
                          <li key={exception}>
                            {exception}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              Financial evidence will appear after
              an authorized investigation.
            </p>
          )}
        </section>
        {/* AI Investigation Summary */}
        <section className="min-w-0 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-5 flex items-center gap-3">
            <BrainCircuit className="text-blue-600" size={23} />
            <h2 className="text-lg font-semibold text-slate-900">
              AI Investigation Summary
            </h2>
          </div>
          {investigation ? (
            <div className="space-y-4">
              {/* Markdown-formatted AI Explanation */}
              <div className="break-words text-sm leading-7 text-slate-700">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    h1: ({ children }) => (
                      <h3 className="mb-3 text-lg font-bold text-slate-900">
                        {children}
                      </h3>
                    ),
                    h2: ({ children }) => (
                      <h3 className="mb-3 mt-5 text-base font-bold text-slate-900">
                        {children}
                      </h3>
                    ),
                    h3: ({ children }) => (
                      <h4 className="mb-2 mt-4 font-semibold text-slate-900">
                        {children}
                      </h4>
                    ),
                    p: ({ children }) => (
                      <p className="mb-3">{children}</p>
                    ),
                    ul: ({ children }) => (
                      <ul className="mb-4 list-disc space-y-1 pl-5">
                        {children}
                      </ul>
                    ),
                    ol: ({ children }) => (
                      <ol className="mb-4 list-decimal space-y-1 pl-5">
                        {children}
                      </ol>
                    ),
                    strong: ({ children }) => (
                      <strong className="font-semibold text-slate-900">
                        {children}
                      </strong>
                    ),
                    hr: () => (
                      <hr className="my-5 border-slate-200" />
                    ),
                    table: ({ children }) => (
                      <div className="my-4 overflow-x-auto">
                        <table className="w-full border-collapse text-left text-xs">
                          {children}
                        </table>
                      </div>
                    ),
                    th: ({ children }) => (
                      <th className="border border-slate-200 bg-slate-50 p-2 font-semibold">
                        {children}
                      </th>
                    ),
                    td: ({ children }) => (
                      <td className="border border-slate-200 p-2">
                        {children}
                      </td>
                    ),
                  }}
                >
                  {investigation.ai_explanation}
                </ReactMarkdown>
              </div>
              {/* AI Model and Request Details */}
              <div className="border-t border-slate-200 pt-3">
                <p className="text-xs text-slate-500">
                  {investigation.explanation_source === 'rules'
                    ? 'Written by matching rules: no AI answer was available that passed the evidence check.'
                    : `Model: ${investigation.model}`}
                </p>
                <p className="mt-1 break-all text-xs text-slate-500">
                  Request ID: {investigation.request_id}
                </p>
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              The AI-generated explanation will appear here
              after the backend investigation completes.
            </p>
          )}
        </section>
      </div>
      {/* Compliance Review */}
      {investigation && (
        <section
          aria-label="Compliance Review"
          className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          <div className="mb-5 flex items-center gap-3">
            <ShieldCheck className="text-blue-600" size={23} />
            <h2 className="text-lg font-semibold text-slate-900">
              Compliance Review
            </h2>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Matching Status</p>
              <p className="mt-1 font-semibold text-slate-900">
                {investigation.compliance_summary.evaluation_status}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Blocked Lines</p>
              <p className="mt-1 font-semibold text-slate-900">
                {investigation.compliance_summary.blocked_line_count}
              </p>
            </div>
            <div className="rounded-lg bg-slate-50 p-4">
              <p className="text-xs text-slate-500">Human Review</p>
              <p className="mt-1 font-semibold text-slate-900">
                {investigation.compliance_summary.requires_human_review
                  ? 'Required'
                  : 'Not required'}
              </p>
            </div>
          </div>
          <div className="mt-5">
            <h3 className="text-sm font-semibold text-slate-800">
              Detected Exception Types
            </h3>
            {investigation.compliance_summary.exception_types.length > 0 ? (
              <ul className="mt-2 list-inside list-disc space-y-1 text-sm text-amber-800">
                {investigation.compliance_summary.exception_types.map(
                  (exception) => (
                    <li key={exception}>{exception}</li>
                  ),
                )}
              </ul>
            ) : (
              <p className="mt-2 text-sm text-slate-500">
                No matching exceptions detected.
              </p>
            )}
          </div>
          {canRequestReview &&
            investigation.compliance_summary.evaluation_status === 'BLOCKED' &&
            investigation.compliance_summary.requires_human_review && (
              <div className="mt-5 border-t border-slate-200 pt-5">
                <h3 className="text-sm font-semibold text-slate-900">
                  Human Exception Review
                </h3>
                <p className="mt-2 text-sm text-slate-600">
                  This invoice requires authorized human review.
                </p>
                <button
                  type="button"
                  onClick={() => void handleRequestReview()}
                  disabled={reviewSubmitting || Boolean(reviewSuccess)}
                  className="mt-4 rounded-lg bg-blue-600 px-5 py-3 font-medium text-white disabled:opacity-50"
                >
                  {reviewSubmitting
                    ? 'Submitting...'
                    : reviewSuccess
                      ? 'Review Requested'
                      : 'Request Exception Review'}
                </button>
                {reviewError && (
                  <p role="alert" className="mt-3 text-sm text-red-600">
                    {reviewError}
                  </p>
                )}
                {reviewSuccess && (
                  <p role="status" className="mt-3 text-sm text-green-700">
                    {reviewSuccess}
                  </p>
                )}
              </div>
            )}
          <p className="mt-5 border-t border-slate-200 pt-3 text-xs text-slate-500">
            Compliance findings are derived from deterministic invoice
            matching. Human review does not authorize financial execution.
          </p>
        </section>
      )}
      {/* Read-only Security Notice */}
      <section className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50 p-5">
        <ShieldCheck
          className="shrink-0 text-blue-600"
          size={23}
        />
        <div>
          <h2 className="text-sm font-semibold text-blue-900">
            Read-only investigation
          </h2>
          <p className="mt-1 text-sm text-blue-800">
            AI investigations retrieve finance evidence and
            generate explanations. They do not approve invoices
            or modify financial transactions.
          </p>
        </div>
      </section>
    </div>
  )
}
