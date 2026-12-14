# Model diagnosis: invoice 08

The local `qwen3-vl:2b` model is a thinking variant (`ollama show ... --modelfile` reports `qwen3-vl-thinking`). A diagnostic using the image and PaddleOCR text requested `think: false` and a 512-token output limit. Ollama returned 2,360 prompt tokens, 512 generated tokens, `done_reason: length`, an empty `response`, and a nonempty `thinking` field discussing the invoice. Thus this request spent its output on reasoning despite the setting. The diagnostic output includes incorrect interpretations, so its reasoning is not a verified transcription.

The later 8,192-context / 4,096-output experiments also returned empty answers, but did not save the raw thinking field, so their exact contents were not verified.

`qwen2.5vl:3b`, using the same local Ollama server, produced a final answer in about 355 seconds on CPU. It omitted the issue date and did not reliably preserve the handwritten bank correction. See the saved Qwen2.5 experiment for its raw output and review.
