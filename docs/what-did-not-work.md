# What did not work

Measured on our PC. A line here may turn out differently on another card or driver.

## With Qwen4-35B-A3B on two RX 580

| Try | Result | Note |
|---|---|---|
| Continuous compute load to hold the clocks | 2.6 tok/s | replaced by short copies |
| `GGML_VK_KEEPWARM=32`, or `8,1000` | 24.8 and 25.5 tok/s against 26.1 with `8` | |
| Q6_K without shared memory, one column | 14 % slower | kept for batches only |
| `ngram-map-k` speculation, 16 tokens | JSON 29.2 to 7.5 tok/s, nothing on code and prose | |
| `ngram-mod` added to MTP | no gain | a first gain of 12 % was false: the warm-up asked the measured questions |
| DFlash Q8_0 draft, 3 tokens | 14.1 tok/s against 29.2 | measured without a full warm-up |
| 3 or 4 MTP tokens instead of 2 | slower on average, faster on JSON | |
| `--spec-draft-p-min 0.4` | 57.7 against 62.3 tok/s | same 12 texts |
| Draft and model fused in one computation | about +1 % | 383 more lines: dropped |
| First submit after 2 or 8 operations | [no gain](../results/server-v4-first-submit-nodes-2.json) | v4 |
| `GGML_VK_MAX_NODES_PER_SUBMIT=16` | [3 % slower](../results/server-v4-max-nodes-16.json) | v4 |
| Experts of 10 layers computed by the other card | [55.0 against 66.9 tok/s](../results/server-v4-experts-crossed.json) | v4 |
| Core clock of 1400 MHz on the second card too | driver crash | the first card holds it at factory voltage |
| Two texts in two separate slots | 2 x 10.5 tok/s | 2 x 24.9 with `-kvu` |

## With Qwen3.5-4B on one RX 580

The three `GGML_VK_DISABLE_*` rows were measured on the official build, on the compute queue. The two others were measured on our first build, on the graphics queue, which explains the higher speeds.

| Try | tok/s | Without |
|---|---|---|
| Emulated dot product, [PR 34291](https://github.com/ggml-org/llama.cpp/pull/34291) | 32.6 | 41.2 |
| `GGML_VK_DISABLE_GRAPH_OPTIMIZE` | 23.5 | 24.5 |
| `GGML_VK_DISABLE_FUSION` | 15.8 | 24.5 |
| `GGML_VK_DISABLE_ASYNC` | 24.4 | 24.5 |
| Two cards, `-sm tensor`, PCIe x4 and x16 | 11.0 | 32.6 on one card |

## Mistakes we made, and corrected

- **A record of 34.8 tok/s was the best of seven runs.** The median of the same setting was 33.0. The 34.1 of [how-it-works.md](how-it-works.md) is the median of three later runs, alternated with the next step.
- **A quality score looked lower for v3** (30 against 34 of 41) because the older build had a second pass for answers that were cut. With the same passes: 35 against 34.
- **24.9 TFLOP/s in FP32** was the compiler removing identical computations. The real value is 6.24.
- **"Attention is slow"** was the one-time compilation of the shaders.
- **Three launch tests failed** because another measurement was using the cards. Run one thing at a time.
