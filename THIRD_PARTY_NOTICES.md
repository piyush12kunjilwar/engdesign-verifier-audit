# Third-party notices

## EngDesign

This project audits EngDesign (https://github.com/AGI4Engineering/EngDesign, commit
c8ec338cc5f846d792d93728b00c9448111139e5). The EngDesign repository is not included here;
`README.md` step 1 clones it into `vendor/`, which git ignores.

This repository does contain short excerpts of EngDesign material: prompt and checker lines
quoted in `static_audit.csv` and `audit_parts/`, the text that `src/leaderboard.py` replaces in
two evaluators, and values read from the stored model logs (for example the controller gains in
`zc01_stability.csv`). EngDesign is distributed under the following license:

```
MIT License

Copyright (c) 2025 EngDesign Benchmark Team

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Engineering sources

The textbooks, web pages and datasheet cited in `SOURCES.md` are not included. Two are
copyrighted. `SOURCES.md` gives each one's URL and the SHA-256 of the copy that was read.
