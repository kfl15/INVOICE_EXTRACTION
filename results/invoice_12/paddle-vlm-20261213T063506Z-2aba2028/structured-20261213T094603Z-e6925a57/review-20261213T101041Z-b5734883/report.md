# Invoice review

Human review is required. No invoice was registered.

- **SUPPLIER_CONFLICT**: Supplier name conflicts with registration number; master lists みらいITソリューションズ株式会社 (P-1005). Review original before selecting a partner.
- **LINE_MULTIPLICATION**: Line 1: quantity × unit price does not equal amount
- **SOURCE_VALUES_REVIEW**: Line 1: verify quantity and unit price against the original; calculations cannot prove they were printed
- **SOURCE_VALUES_REVIEW**: Line 2: verify quantity and unit price against the original; calculations cannot prove they were printed
- **LINE_MULTIPLICATION**: Line 3: quantity × unit price does not equal amount
- **SOURCE_VALUES_REVIEW**: Line 3: verify quantity and unit price against the original; calculations cannot prove they were printed
- **POSSIBLE_NEGATIVE**: Line 3: OCR contains a triangle before 30000; check whether it is a negative discount
- **SUBTOTAL_MISMATCH**: Line amounts sum to 600,000; draft subtotal is 540,000
- **TAX_MISMATCH**: API-style tax is 60,000; draft tax is 54,000
- **HUMAN_REVIEW_REQUIRED**: Compare draft to original invoice, including any handwritten changes. Bank details cannot be registered via this API.
