# How it works

The patch is about 5,100 added lines on llama.cpp b13638, mostly in `ggml/src/ggml-vulkan`. It builds on what llama.cpp already has: its fused MoE kernels, its MTP support, its option for the graphics queue.

## Where the time went

Measured on our RX 580 with small Vulkan tests (AMD driver 26.1.1, Windows 10):

| Measurement | Value |
|---|---|
| Small dispatch + barrier, compute queue | 53.8 µs |
| Small dispatch + barrier, graphics queue | **1.13 µs** |
| Reading VRAM by 32-bit words, to FP32 | 231 GB/s |
| Reading VRAM by bytes, to FP32 | **48.7 GB/s** |
| Reading VRAM as FP16, to FP32 | 55.7 GB/s |
| PCIe to host, x4 / x16 slot | 2.7 / 8.2 GB/s |

So on this driver, a graph with thousands of small operations spends most of its time in barriers on the compute queue, and kernels that read weights byte by byte use a fifth of the memory speed.

## What the patch changes

| Change | Why | Active |
|---|---|---|
| Graphics queue chosen on GCN with the AMD Windows driver | 50 µs less per barrier | by default. The official build has it as an option, `GGML_VK_ALLOW_GRAPHICS_QUEUE=1` |
| `LIGHTNING_INDEXER` fits in 32 KB of shared memory | it ran on the CPU before | by default |
| Short GPU copies between graphs ("keepwarm") | the cards lower their clocks between two tokens | `GGML_VK_KEEPWARM=8` |
| llama.cpp's fused MoE kernels, tuned: 32-bit reads for IQ2 and IQ3, more rows per group, used up to 32 tokens instead of 2 (gate + up) and 8 (weighted sum) | fewer passes, faster reads | by default, GCN only |
| Small inputs are written in the command buffer | 11 to 15 waits less per graph and per card | by default |
| Reading a result no longer waits for the whole graph | the CPU prepares the next step meanwhile | by default |
| Weights interleaved by 64 rows (idea from [Rosetta-Valight](https://github.com/yuyoi/Rosetta-Valight)) | matches the 64 lanes of a GCN wave | `GGML_VK_REPACK=all` |
| Kernels for 2 to 16 columns that share the input | batches of draft tokens cost little more than one token | by default, GCN only |
| Compiled shaders kept on disk | first answer from about 11 s to 3.5 s | by default |
| MTP head limited to 65,536 tokens | the head scored 248,320 tokens per draft | `--spec-draft-vocab` |
| The indexer is skipped while its selection keeps every token | in a short context it computed a choice that changed nothing | by default |
| The state of the delta-net layers is written in place | one copy less per layer | by default |
| Input vectors loaded by batches in the kernels for several columns | fewer waits between lanes | by default, GCN only |
| Top-k preselection | only the candidates are copied, not the whole vocabulary (all of it if a logit is NaN) | by default |

It also fixes two wrong results of llama.cpp that we met on the way: matrix-vector products when the step between batches of the input is not a multiple of 4, for quantized types and for non-contiguous FP16.

## Steps

Speed after each step. The first two rows are `llama-bench` without a draft module, the others are the server on our three reference prompts, at temperature 0:

| Step | tok/s |
|---|---|
| Official b13638, default settings (`llama-bench`) | 8.4 |
| Graphics queue, indexer on the card, keepwarm, MoE kernels tuned (`llama-bench`) | 29.5 |
| MTP draft module | 34.1 |
| Useless waits removed | 45.2 |
| Fusions and short draft vocabulary | 52.6 |
| Interleaved weights | 61.7 |
| v3 | 64.2 |
| v4 | 67.3 |

## Switches

| Variable | Default | Effect |
|---|---|---|
| `GGML_VK_KEEPWARM` | off | size in MB of the copies that keep the clocks up; `8` is the best we found. Uses a little more power between tokens |
| `GGML_VK_REPACK` | off | `all`, or a list such as `iq2_xs,q5_k`. AMD GCN only. `all` means IQ2_XS, IQ2_S, IQ3_XXS, Q5_K and Q6_K: the other types keep their usual order |
| `GGML_VK_REPACK_COLS` | automatic | largest batch computed by the interleaved kernels |
| `GGML_VK_SHADER_CACHE` | on, in the user's cache folder | another folder, or `0` to turn it off |
| `GGML_VK_SHADER_CACHE_MAX_MB` | 512 | the oldest files are removed above this size |
| `GGML_VK_INPUT_SNAPSHOT_KB` | 256 | largest input written in the command buffer; `0` restores the former path |
| `GGML_VK_DISABLE_GRAPHICS_QUEUE` | unset | set it to go back to the compute queue |
| `GGML_VK_VISIBLE_DEVICES=0,1` | | not ours, but needed with two identical cards: otherwise only one is used on our PC |
| `GGML_PTRACE=<file>` | off | writes a host-side timeline, for debugging |

The other `GGML_VK_*` variables read by the patch are for tuning. Do not use `GGML_VK_BARRIER_MODE=2`: it leaves out synchronization that transfers need.

`--spec-draft-vocab <file>` takes a JSON array of token ids. The target model still verifies every token with its whole vocabulary, so the list changes the speed, not the choice of the tokens at temperature 0. The list helps the languages it covers (French 46.9 tok/s against 44.5 without it) and hurts others (Russian 29.3 against 47.3). `scripts/draft-vocab/build.py`, in the patch, builds a list from your own texts.

## Before you use it on something else

- Several changes reach every card: `fma` replaced by multiply and add in all matrix-vector shaders, the Q5_K and Q6_K shaders, small inputs in the command buffer, results read without waiting, the indexer, the shader cache, the scheduler, the sampling. They were tested on RX 580 only. No NVIDIA, Intel or newer AMD card was tried.
- The results are not bit-identical to the official build, because the additions are done in another order. The [perplexity](results.md#quality) is the same within the measurement error.
- The patch is one block. It was not submitted to llama.cpp. Parts of it could be, one at a time, by someone who can maintain them.
