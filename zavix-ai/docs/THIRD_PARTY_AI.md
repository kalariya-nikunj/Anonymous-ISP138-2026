# Third-party parts of the optional on-device AI

**Setup (once, after cloning):** `.\.venv\Scripts\python scripts\fetch_ai_runtime.py` downloads the three runtime files below into `web/static/` and checks their SHA-256. They are not stored in git (see the note at the end).

| Part | Version | Licence | Where it lives | Source |
|---|---|---|---|---|
| transformers.js (`@huggingface/transformers`) | 4.3.2 | Apache-2.0 | `web/static/transformers.min.js` (+ `LICENSE-transformers-js.txt`) | npm package, downloaded 19 Dec 2026 (2.3 MB) |
| ONNX Runtime Web | 1.31.0-dev.20260914-8d85527a0 | MIT (per its package.json) | `web/static/ort-wasm-simd-threaded.asyncify.mjs` (53 KB) and `.asyncify.wasm` (27 MB) | npm package `onnxruntime-web`, downloaded 19 Dec 2026 (33 MB) |
| SmolLM2-360M-Instruct (official ONNX build, file `onnx/model_q4f16.onnx`, ~273 MB) | - | Apache-2.0 (the model card's licence field) | **not stored in this project**: each visitor's browser downloads it once from huggingface.co and keeps it in its own cache | Hugging Face `HuggingFaceTB/SmolLM2-360M-Instruct` |

Tried and rejected on 19 Dec 2026: `onnx-community/Qwen2.5-0.5B-Instruct` (`q4f16`, 483 MB, Apache-2.0). In this browser it produced one-word junk ("QUESTION"), a known problem of Qwen models in 16-bit math on some GPUs. Its `q4` build (786 MB) was not tried.

The vendored runtime files are unmodified copies of the npm files. (On 20 Dec 2026 GitHub push protection flagged `transformers.min.js` line 40 as a possible "Mistral AI API key": a false positive - that line is a list of library class names such as `Mistral3ForConditionalGeneration`. Shortening an unrelated link in the file did not help.) The raw download folder (`data/vendor_dl/`) is git-ignored.
To update the pinned versions: edit the URLs and checksums in `scripts/fetch_ai_runtime.py` (or by hand: `npm pack @huggingface/transformers` and `npm pack onnxruntime-web@<the version transformers.js lists>` into a new folder,
copy `dist/transformers.min.js` and the `asyncify` `.mjs`/`.wasm` pair (the names transformers.js requests), then run the tests.
