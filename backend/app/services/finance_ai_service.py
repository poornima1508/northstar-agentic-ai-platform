"""Evidence-grounded finance investigation service."""

from backend.app.services.explanation_guard import build_model_evidence
from backend.app.services.invoice_matching_service import evaluate_invoice
from backend.app.services.llm_service import LLMService


def investigate_invoice(invoice_id: str) -> dict:
    """Explain an invoice evaluation without modifying ERP records."""

    if not isinstance(invoice_id, str) or not invoice_id.strip():
        raise ValueError("Invoice ID must be a non-empty string.")

    invoice_id = invoice_id.strip()

    # Retrieve real ERP evidence through the existing matching service.
    evaluation = evaluate_invoice(invoice_id)

    # Supplier-written text is removed before the model sees the evidence.
    evidence = build_model_evidence(evaluation)

    question = (
        f"Investigate invoice {invoice_id} using only the supplied "
        "ERP evaluation evidence. Explain its overall status, "
        "identify each line-level exception, describe the confirmed "
        "price or receipt discrepancy, and recommend appropriate "
        "human review actions. Do not invent missing information "
        "or claim that any records were changed."
    )

    # The language model explains evidence but cannot change ERP data.
    llm = LLMService()
    explanation = llm.generate(
        question=question,
        evidence=evidence,
    )

    return {
        "invoice_id": invoice_id,
        "evaluation": evaluation,
        "ai_explanation": explanation,
        "model": llm.model_name,
        "read_only": True,
    }
