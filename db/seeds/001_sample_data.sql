--
-- PostgreSQL database dump
--

\restrict 8C3loh5K1CVpGC09dR7ZP1Ae1yy8U2bMA3J2Uaf8BVGh1jfD8cqypdRyKvbM6ln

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
-- Data for Name: suppliers; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.suppliers (supplier_id, supplier_name, country_code, currency_code, payment_terms, status, created_at, updated_at) VALUES ('SUP-0001', 'Midwest Industrial Steel LLC', 'US', 'USD', 'NET30', 'ACTIVE', '2026-11-11 00:07:56.682608+00', '2026-11-11 00:07:56.682608+00');
INSERT INTO public.suppliers (supplier_id, supplier_name, country_code, currency_code, payment_terms, status, created_at, updated_at) VALUES ('SUP-0002', 'Great Lakes Components Inc.', 'US', 'USD', 'NET45', 'ACTIVE', '2026-11-11 00:07:56.682608+00', '2026-11-11 00:07:56.682608+00');
INSERT INTO public.suppliers (supplier_id, supplier_name, country_code, currency_code, payment_terms, status, created_at, updated_at) VALUES ('SUP-0003', 'Ontario Precision Parts Ltd.', 'CA', 'CAD', 'NET30', 'ACTIVE', '2026-11-11 00:07:56.682608+00', '2026-11-11 00:07:56.682608+00');
INSERT INTO public.suppliers (supplier_id, supplier_name, country_code, currency_code, payment_terms, status, created_at, updated_at) VALUES ('SUP-0004', 'Atlantic Machinery GmbH', 'DE', 'EUR', 'NET60', 'ACTIVE', '2026-11-11 00:07:56.682608+00', '2026-11-11 00:07:56.682608+00');
INSERT INTO public.suppliers (supplier_id, supplier_name, country_code, currency_code, payment_terms, status, created_at, updated_at) VALUES ('SUP-0005', 'Pacific Industrial Supply Co.', 'US', 'USD', 'NET15', 'ACTIVE', '2026-11-11 00:07:56.682608+00', '2026-11-11 00:07:56.682608+00');


--
-- Data for Name: purchase_orders; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.purchase_orders (po_id, supplier_id, order_date, expected_delivery_date, currency_code, total_amount, status, created_at, updated_at) VALUES ('PO-20841', 'SUP-0001', '2026-11-10', '2026-11-25', 'USD', 50000.00, 'APPROVED', '2026-11-11 00:13:30.876385+00', '2026-11-11 00:13:30.876385+00');


--
-- Data for Name: goods_receipts; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.goods_receipts (receipt_id, po_id, receipt_date, warehouse_code, received_by, status, created_at, updated_at) VALUES ('GR-30001', 'PO-20841', '2026-11-10', 'WH-CHI-01', 'EMP-1001', 'POSTED', '2026-11-11 01:02:20.102423+00', '2026-11-11 01:06:41.677943+00');


--
-- Data for Name: purchase_order_lines; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.purchase_order_lines (po_line_id, po_id, line_number, item_code, item_description, quantity_ordered, unit_of_measure, unit_price, created_at) VALUES ('POL-20841-01', 'PO-20841', 1, 'STEEL-SHEET-001', 'Industrial Steel Sheets', 100.000, 'PCS', 300.00, '2026-11-11 00:59:51.692543+00');
INSERT INTO public.purchase_order_lines (po_line_id, po_id, line_number, item_code, item_description, quantity_ordered, unit_of_measure, unit_price, created_at) VALUES ('POL-20841-02', 'PO-20841', 2, 'STEEL-ROD-001', 'Precision Steel Rods', 200.000, 'PCS', 100.00, '2026-11-11 00:59:51.692543+00');


--
-- Data for Name: goods_receipt_lines; Type: TABLE DATA; Schema: public; Owner: -
--

INSERT INTO public.goods_receipt_lines (receipt_line_id, receipt_id, po_id, po_line_id, quantity_received, quantity_rejected, created_at) VALUES ('GRL-30001-01', 'GR-30001', 'PO-20841', 'POL-20841-01', 100.000, 0.000, '2026-11-11 01:03:22.547023+00');
INSERT INTO public.goods_receipt_lines (receipt_line_id, receipt_id, po_id, po_line_id, quantity_received, quantity_rejected, created_at) VALUES ('GRL-30001-02', 'GR-30001', 'PO-20841', 'POL-20841-02', 150.000, 0.000, '2026-11-11 01:03:22.547023+00');


--
-- PostgreSQL database dump complete
--

\unrestrict 8C3loh5K1CVpGC09dR7ZP1Ae1yy8U2bMA3J2Uaf8BVGh1jfD8cqypdRyKvbM6ln
