# Invoice review

Human review is required. No invoice was registered.

- **SUPPLIER_CONFLICT**: Supplier name conflicts with registration number; master lists 東京フーズ株式会社 (P-1003). Review original before selecting a partner.
- **SOURCE_VALUES_REVIEW**: Line 1: verify quantity and unit price against the original; calculations cannot prove they were printed
- **SOURCE_VALUES_REVIEW**: Line 2: verify quantity and unit price against the original; calculations cannot prove they were printed
- **TAX_MISMATCH**: API-style tax is 8,936; draft tax is 680
- **TOTAL_MISMATCH**: Draft subtotal plus tax does not equal its total
- **HUMAN_REVIEW_REQUIRED**: Compare draft to original invoice, including any handwritten changes. Bank details cannot be registered via this API.
