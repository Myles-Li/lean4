# Third-party files in the downstream checks

The replay script retrieves sources into a user-specified scratch directory. It checks Git blob identities before compiling. Original modules keep their original terms. The HumanEval and vericoding ports adapt material under the MIT notices below. The Vive ports are generated locally by [vive.py](vive.py), with changes described in [MAINLINE.md](MAINLINE.md). No original or ported Vive modules are bundled. Any top-level license for our original scripts or prose does not change the upstream terms.

| Project | Pinned source and notice |
|---|---|
| HumanEval Lean | [HumanEval70](https://github.com/leanprover/human-eval-lean/blob/ebb161b8692fdf5059424f73d9d7389f389dd1a6/HumanEvalLean/HumanEval70.lean) · [MIT](https://github.com/leanprover/human-eval-lean/blob/ebb161b8692fdf5059424f73d9d7389f389dd1a6/LICENSE) |
| Beneficial AI Foundation vericoding | [Claude Sonnet 4 answer LJ0077](https://github.com/Beneficial-AI-Foundation/vericoding/blob/b265a3b2bce31e09d264306f419e810d02f98f44/vericoded/lean/verified-cogen/claude-sonnet-4/LJ0077.lean) · [repository MIT license](https://github.com/Beneficial-AI-Foundation/vericoding/blob/b265a3b2bce31e09d264306f419e810d02f98f44/LICENSE) |
| Vive | [Vive contributors, 2026](https://github.com/vive-code-lang/vive/tree/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/core/Vive) · [Apache-2.0 WITH LLVM-exception](https://github.com/vive-code-lang/vive/blob/578b8cbd47a40c5ce46f0ed8293ec93e4bf4254b/LICENSE) |
| Argument Computer Ix | [ArraySpec](https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/IxCC/IxCC/Src/ArraySpec.lean) · [Apache-2.0 or MIT](https://github.com/argumentcomputer/ix/blob/c160d10a6ef6959f48dbc7e68c3a400a0b361207/README.md#license) |
| Lanes | [ByteArray](https://github.com/tacitresearch/lanes/blob/4d4488ebcc3dc89da4ae43463f02dfee09028e52/Lanes/Proof/ByteArray.lean) · [Apache-2.0](https://github.com/tacitresearch/lanes/blob/4d4488ebcc3dc89da4ae43463f02dfee09028e52/LICENSE) |
| Alok Singh, LeviCivita | [Core.lean](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/LeviCivita/Core.lean#L1420-L1447) · [README states MIT](https://github.com/alok/LeviCivita/blob/107326874e9fbd12d514c26f72c8cfc9549db94b/README.md#L53-L55) |

The LeviCivita checks reference the original repository. Neither its source nor the generated excerpts are bundled. We found the MIT designation in the pinned README but no standalone license text at the common root paths checked. Readers should refer to the upstream repository for its terms.

## HumanEval Lean

```text
The MIT License

Copyright (c) Markus Himmel
Copyright (c) OpenAI (https://openai.com)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

## Vericoding

```text
MIT License

Copyright (c) 2025 Beneficial AI Foundation

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
