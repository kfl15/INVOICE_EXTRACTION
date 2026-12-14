# Sample invoice evaluation

Automatic checks only; all invoices require human review. No invoice was registered.

| Invoice | Outcome | Automatic findings |
|---|---|---|
| invoice_01.pdf | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION |
| invoice_02.pdf | draft created | CURRENCY, SUPPLIER_CONFLICT |
| invoice_03.pdf | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION, TAX_MISMATCH, TOTAL_MISMATCH |
| invoice_04.jpg | draft created | SUPPLIER_CONFLICT |
| invoice_05.jpg | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION, LINE_MULTIPLICATION |
| invoice_06.jpg | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION |
| invoice_07.jpg | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION |
| invoice_08.jpg | draft created | SUPPLIER_CONFLICT, TAX_MISMATCH, TOTAL_MISMATCH |
| invoice_09.pdf | draft created | SUPPLIER_CONFLICT, TOTAL_MISMATCH |
| invoice_10.jpg | draft created | SUPPLIER_REGISTRATION_UNMATCHED, LINE_MULTIPLICATION, SUBTOTAL_MISMATCH, TAX_MISMATCH |
| invoice_11.jpg | draft created | SUPPLIER_REGISTRATION_UNMATCHED, LINE_MULTIPLICATION, LINE_MULTIPLICATION, LINE_MULTIPLICATION, LINE_MULTIPLICATION, SUBTOTAL_MISMATCH, TAX_MISMATCH |
| invoice_12.jpg | draft created | SUPPLIER_CONFLICT, LINE_MULTIPLICATION, LINE_MULTIPLICATION, POSSIBLE_NEGATIVE, SUBTOTAL_MISMATCH, TAX_MISMATCH |

## Automatic findings

- SUPPLIER_CONFLICT: 10 invoice(s)
- LINE_MULTIPLICATION: 8 invoice(s)
- TAX_MISMATCH: 5 invoice(s)
- TOTAL_MISMATCH: 3 invoice(s)
- SUBTOTAL_MISMATCH: 3 invoice(s)
- SUPPLIER_REGISTRATION_UNMATCHED: 2 invoice(s)
- CURRENCY: 1 invoice(s)
- POSSIBLE_NEGATIVE: 1 invoice(s)

## Possible duplicates

- invoice_01.pdf, invoice_07.jpg: same extracted supplier registration number and invoice number (YM-2026-0107). Verify against originals.

This comparison is an evaluation only. The registration step separately checks for an exact partner-code and invoice-number duplicate.
A draft can still contain incorrect values even when checks pass. Source and model output are linked in results.json.
A supplier or tax warning may reflect extraction error rather than an error on the invoice.
