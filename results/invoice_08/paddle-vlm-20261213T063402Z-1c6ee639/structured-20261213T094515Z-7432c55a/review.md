# Manual review of draft JSON

- Supplier is wrong: the output chose the invoice recipient rather than 東京フーズ株式会社, the issuer.
- Tax is incomplete: the invoice shows 680 plus 8,256, but JSON reports only 680.
- The second line's quantity and unit price are not printed on the invoice, yet the model supplied 1 and 6,800.
- The handwritten bank change remains a mandatory human-review item. The note is not enough to establish the correct account.
- Draft is not suitable for registration. Model output has not been independently validated against the schema.
