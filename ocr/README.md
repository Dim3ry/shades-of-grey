# Pot-label reader files

Minifolio reads paint-pot labels on the phone itself, with the free Tesseract engine.
Since v18.3 these files live here, in the app's own folder, instead of being downloaded
from other websites on the first scan. That means scanning works offline from the start,
and the app talks to no outside website when you scan.

| File | What it is | Where it came from |
|---|---|---|
| `tesseract-core-simd-lstm.js` / `.wasm` | The engine (faster version for most phones) | [tesseract.js-core](https://github.com/naptha/tesseract.js-core) v5.1.1, commit `027867a` |
| `tesseract-core-lstm.js` / `.wasm` | The engine (version for older phones) | same |
| `eng.traineddata` | English letter shapes (the "4.0.0_best_int" set, unzipped) | [naptha/tessdata](https://github.com/naptha/tessdata), `gh-pages` branch, commit `806cd9a` |
| Leptonica, libtiff, zlib, libpng, libjpeg, giflib and libwebp | Seven more open-source libraries that are already built into the engine files above (they are not separate files) | Named in tesseract.js-core v5.1.1's `build.sh` and `.gitmodules`; sources listed below |
| `ocr-worker.js` | Minifolio's own small script that runs the engine | written for Minifolio |

The engine and the English data are © their authors and licensed under the Apache
License 2.0 (copy in `LICENSE-tesseract.txt`). They are unchanged.

These libraries are inside the engine build and are unchanged. tesseract.js-core v5.1.1's `build.sh`
builds each one and `build-scripts/build-leptonica.sh` hands them to Leptonica (and so to the engine).
Their licence texts are copied word for word from each project:

| Library | Licence file | Copied from |
|---|---|---|
| Leptonica | `LICENSE-leptonica.txt` | the project's `leptonica-license.txt` |
| libtiff | `LICENSE-libtiff.txt` | its `COPYRIGHT` file |
| zlib | `LICENSE-zlib.txt` | `LICENSE` at github.com/madler/zlib (main branch, fetched 1 December 2026) |
| libpng | `LICENSE-libpng.txt` | `LICENSE` at github.com/glennrp/libpng (libpng16 branch, fetched 1 December 2026) |
| libjpeg | `LICENSE-libjpeg.txt` | the "LEGAL ISSUES" section of `README` (IJG release 9a) at github.com/LuaDist/libjpeg, the copy tesseract.js-core uses |
| giflib | `LICENSE-giflib.txt` | `COPYING` at github.com/mirrorer/giflib, the copy tesseract.js-core uses |
| libwebp | `LICENSE-libwebp.txt` | `COPYING` at github.com/webmproject/libwebp (main branch, fetched 1 December 2026) |

The tesseract.js-core repository also builds openlibm. It is not listed above because I could not confirm that it is linked into the final engine files.
