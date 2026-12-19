"""Download the runtime files for the OPTIONAL on-device AI into web/static/ (they are not stored in git).

  .\\.venv\\Scripts\\python scripts\\fetch_ai_runtime.py

Why not in git: GitHub's secret scanner wrongly flags transformers.min.js (a list of model class names that includes
"Mistral...") as an API key and blocks the upload. The files are public, pinned to exact versions and checked against
SHA-256 checksums below, so you always get byte-for-byte the same files that were tested.

  transformers.js 4.3.2 (Apache-2.0)        ->  web/static/transformers.min.js
  ONNX Runtime Web 1.31.0-dev (MIT)         ->  web/static/ort-wasm-simd-threaded.asyncify.mjs / .wasm   (27 MB)

Needs internet once (about 35 MB from registry.npmjs.org). No Node.js needed. Re-running is safe.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "transformers": ("https://registry.npmjs.org/@huggingface/transformers/-/transformers-4.3.2.tgz",
                     {"package/dist/transformers.min.js": ("transformers.min.js",
                                                             "8b5a3171f8876bab2b1820a7d65eb87628e3d30bb5ea85b9dd398e76eb34decb")}),
    "onnxruntime-web": ("https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-1.31.0-dev.20260914-8d85527a0.tgz",
                        {"package/dist/ort-wasm-simd-threaded.asyncify.mjs": ("ort-wasm-simd-threaded.asyncify.mjs",
                                                                                "0966b6105cd936744498aa60df7a22cbd47af3374dbc64a9ab561c08a71e3611"),
                         "package/dist/ort-wasm-simd-threaded.asyncify.wasm": ("ort-wasm-simd-threaded.asyncify.wasm",
                                                                                 "49871f5a4409519797e127440868a6d1923339d9185907f301a5b2a1d90af082")}),
}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", type=Path, default=ROOT / "web" / "static", help="where to put the files (default web/static)")
    a = ap.parse_args()
    a.dest.mkdir(parents=True, exist_ok=True)
    for name, (url, files) in PACKAGES.items():
        have = all((a.dest / f).exists() and sha256((a.dest / f).read_bytes()) == h for f, h in files.values())
        if have:
            print(f"ok       {name}: already installed and checked")
            continue
        print(f"download {name} ... ", end="", flush=True)
        with urllib.request.urlopen(url, timeout=120) as r:  # a plain public file download
            blob = r.read()
        print(f"{len(blob) / 1e6:.1f} MB")
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as t:
            for member, (target, want) in files.items():
                data = t.extractfile(member).read()
                if sha256(data) != want:
                    print(f"STOP: {target} does not match the checked version (got {sha256(data)[:12]}...). Nothing was written for it.")
                    return 1
                (a.dest / target).write_bytes(data)
                print(f"  wrote  {target}  ({len(data) / 1e6:.2f} MB, checksum ok)")
    print("Done. The on-device AI switch on the Assistant page can now be used.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
