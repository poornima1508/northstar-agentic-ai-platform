--
-- PostgreSQL database dump
--

\restrict fnnqetHZXpRjhwT1hGHuT783mgT5yrSu2I0K85t6oFZVePdzz9VOZ6IAeoLyss6

-- Dumped from database version 18.6 (Debian 18.6-1.pgdg13+2)
-- Dumped by pg_dump version 18.6 (Debian 18.6-1.pgdg13+2)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: post_goods_receipt(character varying); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.post_goods_receipt(p_receipt_id character varying) RETURNS void
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_po_id VARCHAR(20);
BEGIN
    SELECT gr.po_id
    INTO v_po_id
    FROM goods_receipts gr
    WHERE gr.receipt_id = p_receipt_id;

    IF v_po_id IS NULL THEN
        RAISE EXCEPTION 'Receipt % does not exist', p_receipt_id;
    END IF;

    -- Serialize posting operations for this purchase order.
    PERFORM 1
    FROM purchase_orders
    WHERE po_id = v_po_id
    FOR UPDATE;

    -- Verify receipt status and purchase order approval.
    IF NOT EXISTS (
        SELECT 1
        FROM goods_receipts gr
        JOIN purchase_orders po ON po.po_id = gr.po_id
        WHERE gr.receipt_id = p_receipt_id
          AND gr.status = 'DRAFT'
          AND po.status = 'APPROVED'
    ) THEN
        RAISE EXCEPTION 'Receipt is not eligible for posting';
    END IF;

    -- Reject receipts without line items.
    IF NOT EXISTS (
        SELECT 1
        FROM goods_receipt_lines
        WHERE receipt_id = p_receipt_id
    ) THEN
        RAISE EXCEPTION 'Receipt has no line items';
    END IF;

    -- Validate cumulative quantities.
    IF EXISTS (
        SELECT 1
        FROM purchase_order_lines pol
        LEFT JOIN goods_receipt_lines grl
            ON grl.po_line_id = pol.po_line_id
        LEFT JOIN goods_receipts gr
            ON gr.receipt_id = grl.receipt_id
        WHERE pol.po_id = v_po_id
        GROUP BY pol.po_line_id, pol.quantity_ordered
        HAVING COALESCE(
            SUM(
                CASE
                    WHEN gr.status = 'POSTED'
                      OR gr.receipt_id = p_receipt_id
                    THEN grl.quantity_received
                    ELSE 0
                END
            ), 0
        ) > pol.quantity_ordered
    ) THEN
        RAISE EXCEPTION 'Received quantity exceeds ordered quantity';
    END IF;

    UPDATE goods_receipts
    SET status = 'POSTED',
        updated_at = CURRENT_TIMESTAMP
    WHERE receipt_id = p_receipt_id;
END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: goods_receipt_lines; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.goods_receipt_lines (
    receipt_line_id character varying(30) NOT NULL,
    receipt_id character varying(30) NOT NULL,
    po_id character varying(20) NOT NULL,
    po_line_id character varying(30) NOT NULL,
    quantity_received numeric(15,3) NOT NULL,
    quantity_rejected numeric(15,3) DEFAULT 0 NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT goods_receipt_lines_check CHECK (((quantity_rejected >= (0)::numeric) AND (quantity_rejected <= quantity_received))),
    CONSTRAINT goods_receipt_lines_quantity_received_check CHECK ((quantity_received > (0)::numeric))
);


--
-- Name: goods_receipts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.goods_receipts (
    receipt_id character varying(30) NOT NULL,
    po_id character varying(20) NOT NULL,
    receipt_date date NOT NULL,
    warehouse_code character varying(20) NOT NULL,
    received_by character varying(100) NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT goods_receipts_received_by_check CHECK ((length(TRIM(BOTH FROM received_by)) > 0)),
    CONSTRAINT goods_receipts_status_check CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'POSTED'::character varying, 'CANCELLED'::character varying])::text[]))),
    CONSTRAINT goods_receipts_warehouse_code_check CHECK ((length(TRIM(BOTH FROM warehouse_code)) > 0))
);


--
-- Name: purchase_order_lines; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.purchase_order_lines (
    po_line_id character varying(30) NOT NULL,
    po_id character varying(20) NOT NULL,
    line_number integer NOT NULL,
    item_code character varying(30) NOT NULL,
    item_description character varying(200) NOT NULL,
    quantity_ordered numeric(15,3) NOT NULL,
    unit_of_measure character varying(10) NOT NULL,
    unit_price numeric(15,2) NOT NULL,
    line_total numeric(18,2) GENERATED ALWAYS AS ((quantity_ordered * unit_price)) STORED,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT purchase_order_lines_item_description_check CHECK ((length(TRIM(BOTH FROM item_description)) > 0)),
    CONSTRAINT purchase_order_lines_line_number_check CHECK ((line_number > 0)),
    CONSTRAINT purchase_order_lines_quantity_ordered_check CHECK ((quantity_ordered > (0)::numeric)),
    CONSTRAINT purchase_order_lines_unit_of_measure_check CHECK (((unit_of_measure)::text = ANY ((ARRAY['PCS'::character varying, 'KG'::character varying, 'L'::character varying, 'M'::character varying])::text[]))),
    CONSTRAINT purchase_order_lines_unit_price_check CHECK ((unit_price >= (0)::numeric))
);


--
-- Name: purchase_orders; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.purchase_orders (
    po_id character varying(20) NOT NULL,
    supplier_id character varying(20) NOT NULL,
    order_date date NOT NULL,
    expected_delivery_date date NOT NULL,
    currency_code character(3) NOT NULL,
    total_amount numeric(15,2) NOT NULL,
    status character varying(20) DEFAULT 'DRAFT'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT purchase_orders_check CHECK ((expected_delivery_date >= order_date)),
    CONSTRAINT purchase_orders_currency_code_check CHECK ((currency_code ~ '^[A-Z]{3}$'::text)),
    CONSTRAINT purchase_orders_status_check CHECK (((status)::text = ANY ((ARRAY['DRAFT'::character varying, 'APPROVED'::character varying, 'CLOSED'::character varying, 'CANCELLED'::character varying])::text[]))),
    CONSTRAINT purchase_orders_total_amount_check CHECK ((total_amount >= (0)::numeric))
);


--
-- Name: suppliers; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.suppliers (
    supplier_id character varying(20) NOT NULL,
    supplier_name character varying(200) NOT NULL,
    country_code character(2) NOT NULL,
    currency_code character(3) NOT NULL,
    payment_terms character varying(20) NOT NULL,
    status character varying(20) DEFAULT 'ACTIVE'::character varying NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT suppliers_country_code_check CHECK ((country_code ~ '^[A-Z]{2}$'::text)),
    CONSTRAINT suppliers_currency_code_check CHECK ((currency_code ~ '^[A-Z]{3}$'::text)),
    CONSTRAINT suppliers_payment_terms_check CHECK (((payment_terms)::text = ANY ((ARRAY['NET15'::character varying, 'NET30'::character varying, 'NET45'::character varying, 'NET60'::character varying])::text[]))),
    CONSTRAINT suppliers_status_check CHECK (((status)::text = ANY ((ARRAY['ACTIVE'::character varying, 'INACTIVE'::character varying, 'BLOCKED'::character varying])::text[]))),
    CONSTRAINT suppliers_supplier_name_check CHECK ((length(TRIM(BOTH FROM supplier_name)) > 0))
);


--
-- Name: goods_receipt_lines goods_receipt_lines_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipt_lines
    ADD CONSTRAINT goods_receipt_lines_pkey PRIMARY KEY (receipt_line_id);


--
-- Name: goods_receipt_lines goods_receipt_lines_receipt_id_po_line_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipt_lines
    ADD CONSTRAINT goods_receipt_lines_receipt_id_po_line_id_key UNIQUE (receipt_id, po_line_id);


--
-- Name: goods_receipts goods_receipts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipts
    ADD CONSTRAINT goods_receipts_pkey PRIMARY KEY (receipt_id);


--
-- Name: goods_receipts goods_receipts_receipt_id_po_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipts
    ADD CONSTRAINT goods_receipts_receipt_id_po_id_key UNIQUE (receipt_id, po_id);


--
-- Name: purchase_order_lines purchase_order_lines_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_order_lines
    ADD CONSTRAINT purchase_order_lines_pkey PRIMARY KEY (po_line_id);


--
-- Name: purchase_order_lines purchase_order_lines_po_id_line_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_order_lines
    ADD CONSTRAINT purchase_order_lines_po_id_line_number_key UNIQUE (po_id, line_number);


--
-- Name: purchase_order_lines purchase_order_lines_po_id_po_line_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_order_lines
    ADD CONSTRAINT purchase_order_lines_po_id_po_line_id_key UNIQUE (po_id, po_line_id);


--
-- Name: purchase_orders purchase_orders_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_orders
    ADD CONSTRAINT purchase_orders_pkey PRIMARY KEY (po_id);


--
-- Name: suppliers suppliers_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.suppliers
    ADD CONSTRAINT suppliers_pkey PRIMARY KEY (supplier_id);


--
-- Name: goods_receipt_lines goods_receipt_lines_po_id_po_line_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipt_lines
    ADD CONSTRAINT goods_receipt_lines_po_id_po_line_id_fkey FOREIGN KEY (po_id, po_line_id) REFERENCES public.purchase_order_lines(po_id, po_line_id);


--
-- Name: goods_receipt_lines goods_receipt_lines_receipt_id_po_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipt_lines
    ADD CONSTRAINT goods_receipt_lines_receipt_id_po_id_fkey FOREIGN KEY (receipt_id, po_id) REFERENCES public.goods_receipts(receipt_id, po_id);


--
-- Name: goods_receipts goods_receipts_po_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.goods_receipts
    ADD CONSTRAINT goods_receipts_po_id_fkey FOREIGN KEY (po_id) REFERENCES public.purchase_orders(po_id);


--
-- Name: purchase_order_lines purchase_order_lines_po_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_order_lines
    ADD CONSTRAINT purchase_order_lines_po_id_fkey FOREIGN KEY (po_id) REFERENCES public.purchase_orders(po_id);


--
-- Name: purchase_orders purchase_orders_supplier_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.purchase_orders
    ADD CONSTRAINT purchase_orders_supplier_id_fkey FOREIGN KEY (supplier_id) REFERENCES public.suppliers(supplier_id);


--
-- PostgreSQL database dump complete
--

\unrestrict fnnqetHZXpRjhwT1hGHuT783mgT5yrSu2I0K85t6oFZVePdzz9VOZ6IAeoLyss6
