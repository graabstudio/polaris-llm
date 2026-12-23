# Credits

This patch modifies [llama.cpp](https://github.com/ggml-org/llama.cpp), MIT, Copyright (c) 2023-2026 The ggml authors. Its license is in [LICENSE.llama.cpp](LICENSE.llama.cpp).

## Code or ideas taken from others

| Source | Author | What we use |
|---|---|---|
| [PR 34721](https://github.com/ggml-org/llama.cpp/pull/34721) | candrews | more rows per group for Q8_0 matrix-vector products on GCN; code included |
| [PR 34646](https://github.com/ggml-org/llama.cpp/pull/34646) | xieyiheng00-gif | row limit of scalar flash attention on GCN; code included |
| [PR 31031](https://github.com/ggml-org/llama.cpp/pull/31031) | praneshgo | reduced draft vocabulary: idea, option, public function and part of the code, adapted; the row copy and the list builder are ours |
| [Alon-W/llama.cpp](https://github.com/Alon-W/llama.cpp), commits f71df58bc and df11aa904 | Alon-W | reduced draft head for this model |
| [Rosetta-Valight](https://github.com/yuyoi/Rosetta-Valight) (MIT) | yuyoi | idea of reordering the weights so that 64 rows, one per lane, are read side by side; we wrote our own code |
| [PR 34291](https://github.com/ggml-org/llama.cpp/pull/34291) | candrews | tested, slower on our cards, not included |
| [PR 35586](https://github.com/ggml-org/llama.cpp/pull/35586) | candrews | read for its 32-bit loads of Q4_K and Q5_K; we wrote our own version |

On 2026-12-23, pull requests 34721, 34646 and 31031 were still open: they are the work of their authors, and this repository does not replace them. If you are one of them and want a correction here, please open an issue.

## Model

[Qwen4-35B-A3B](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) by Qwen, quantized by Unsloth. No model file is redistributed here.

## Vocabulary list

`vocab/qwen4-fr-en-code-65k.json` only holds token numbers. They were counted on texts present on our PC (documentation, source code, Windows messages in French, our own project notes) and on small hand-written word lists. The word lists are in the patch, in `scripts/draft-vocab`. The other texts are not redistributed.

## Written with an AI

The code, the measurements and these documents were produced with Claude (Anthropic), driven by a person. Review it before you rely on it.
