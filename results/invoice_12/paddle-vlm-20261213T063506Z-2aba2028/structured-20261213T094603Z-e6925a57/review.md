# Manual review of draft JSON

- Supplier is wrong: the output chose the recipient rather than みらいITソリューションズ株式会社, the issuer.
- The discount is reported as positive 30,000 even though △30,000 is negative; the model described the discount in notes but did not apply the sign to the amount.
- Several quantities and unit prices were supplied for lines that do not have those values printed.
- The sum of extracted line amounts does not equal the printed subtotal, so a deterministic arithmetic check would catch the discount problem.
- Draft is not suitable for registration. Model output has not been independently validated against the schema.
