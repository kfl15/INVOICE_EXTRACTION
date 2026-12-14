# Short demo guide

`review-screen.png` shows the running review screen with invoice 08 and its unverified AI draft, including the handwritten bank change.

For a live demo (under three minutes):

1. Run `python3 start.py`, open http://127.0.0.1:8090, and show the original, extracted text and checks for a saved invoice. Explain that these are unverified drafts and all require human review.
2. Select **DEMO — invoice_01**. Explain that this sample was prepared from PDF text and that the confirmation simulates a reviewer; it is not actual approval. Check the simulation box and click **Confirm review and register**. Show the API result.
3. Repeat the registration to show the exact-duplicate check. Point out that invoice 08's handwritten bank change needs human intervention and is outside the accounting API.

No Japanese-language review is claimed in this demonstration. The mock API's records reset when it stops.
