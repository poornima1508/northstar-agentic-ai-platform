--
-- PostgreSQL database dump
--

\restrict szg2ZKuUd6VmFyzFxtoNUtRoDECzTwKtgqlRvQs6xhUApKzVYCzjekCpnr80AqR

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

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: supplier_invoice_lines; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.supplier_invoice_lines (
    invoice_line_id character varying(30) NOT NULL,
    invoice_id character varying(30) NOT NULL,
    po_line_id character varying(30) NOT NULL,
    line_number integer NOT NULL,
    quantity_invoiced numeric(15,3) NOT NULL,
    unit_price numeric(15,2) NOT NULL,
    line_total numeric(18,2) GENERATED ALWAYS AS ((quantity_invoiced * unit_price)) STORED,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT supplier_invoice_lines_line_number_check CHECK ((line_number > 0)),
    CONSTRAINT supplier_invoice_lines_quantity_invoiced_check CHECK ((quantity_invoiced > (0)::numeric)),
    CONSTRAINT supplier_invoice_lines_unit_price_check CHECK ((unit_price >= (0)::numeric))
);


--
-- Name: supplier_invoice_lines supplier_invoice_lines_invoice_id_line_number_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.supplier_invoice_lines
    ADD CONSTRAINT supplier_invoice_lines_invoice_id_line_number_key UNIQUE (invoice_id, line_number);


--
-- Name: supplier_invoice_lines supplier_invoice_lines_invoice_id_po_line_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.supplier_invoice_lines
    ADD CONSTRAINT supplier_invoice_lines_invoice_id_po_line_id_key UNIQUE (invoice_id, po_line_id);


--
-- Name: supplier_invoice_lines supplier_invoice_lines_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.supplier_invoice_lines
    ADD CONSTRAINT supplier_invoice_lines_pkey PRIMARY KEY (invoice_line_id);


--
-- Name: supplier_invoice_lines supplier_invoice_lines_invoice_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.supplier_invoice_lines
    ADD CONSTRAINT supplier_invoice_lines_invoice_id_fkey FOREIGN KEY (invoice_id) REFERENCES public.supplier_invoices(invoice_id);


--
-- Name: supplier_invoice_lines supplier_invoice_lines_po_line_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.supplier_invoice_lines
    ADD CONSTRAINT supplier_invoice_lines_po_line_id_fkey FOREIGN KEY (po_line_id) REFERENCES public.purchase_order_lines(po_line_id);


--
-- PostgreSQL database dump complete
--

\unrestrict szg2ZKuUd6VmFyzFxtoNUtRoDECzTwKtgqlRvQs6xhUApKzVYCzjekCpnr80AqR
