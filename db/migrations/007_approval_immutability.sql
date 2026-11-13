-- Northstar Finance Intelligence
-- Protect completed approval decisions from modification.

CREATE OR REPLACE FUNCTION public.protect_completed_approval()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status IN ('APPROVED', 'REJECTED') THEN
            RAISE EXCEPTION
                'Completed approval records cannot be deleted.';
        END IF;

        RETURN OLD;
    END IF;

    IF OLD.status IN ('APPROVED', 'REJECTED') THEN
        RAISE EXCEPTION
            'Completed approval records cannot be modified.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER protect_completed_approval_trigger
BEFORE UPDATE OR DELETE
ON public.invoice_approval_requests
FOR EACH ROW
EXECUTE FUNCTION public.protect_completed_approval();
