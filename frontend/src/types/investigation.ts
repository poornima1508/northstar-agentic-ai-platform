
export type InvoiceLineStatus = 'MATCHED' | 'BLOCKED'

export type InvoiceEvaluationStatus = 'MATCHED' | 'BLOCKED'

export type PriceCheckStatus = 'PASS' | 'PRICE_EXCEPTION'

export type QuantityCheckStatus =
  | 'PASS'
  | 'OVER_INVOICED'
  | 'RECEIPT_SHORTAGE'
  | 'TOTAL_OVERBILLED'

export interface PriceCheck {
  po_unit_price: number
  invoice_unit_price: number
  price_difference: number
  /** Null when a free item was charged: no percentage exists. */
  variance_percent: number | null
  tolerance_percent: number
  exceeds_tolerance: boolean
  status: PriceCheckStatus
}

export interface QuantityCheck {
  po_quantity: number
  received_quantity: number
  invoiced_quantity: number
  /** Billed for the same order line on other invoices. */
  other_invoiced_quantity?: number
  missing_receipt_quantity: number
  exceeds_ordered: boolean
  exceeds_received: boolean
  status: QuantityCheckStatus
}

export interface InvoiceLineEvaluation {
  invoice_line_id: string | number
  item_description: string
  status: InvoiceLineStatus
  exceptions: string[]
  price_check: PriceCheck
  quantity_check: QuantityCheck
}

export interface InvoiceEvaluation {
  invoice_id: string
  erp_invoice_status: string
  currency_code?: string
  evaluation_status: InvoiceEvaluationStatus
  line_count: number
  lines: InvoiceLineEvaluation[]
}

export interface ComplianceSummary {
  invoice_id: string
  evaluation_status: InvoiceEvaluationStatus
  blocked_line_count: number
  exception_types: string[]
  requires_human_review: boolean
}

export interface InvestigationResponse {
  invoice_id: string
  evaluation: InvoiceEvaluation
  compliance_summary: ComplianceSummary
  ai_explanation: string
  explanation_source?: 'model' | 'model_retry' | 'rules' | null
  model: string
  read_only: boolean
  audit_event_id: number
  request_id: string
}
