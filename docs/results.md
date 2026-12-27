# Results

## v4, the published version

Measured on 2026-12-25, 26 and 27, on the PC described below, now with 32 GB of RAM on two channels. Tokens per second, FAST profile, temperature 0, factory clocks unless noted.

| Test | v3 | v4 |
|---|---|---|
| Server, 3 French prompts, 192 tokens, alternated runs | [63.2, 64.2, 64.2](../results/server-v3-fast-same-day.json) | [67.2, 67.3, 67.4](../results/server-v4-fast.json) |
| Same prompts, `bench.py` of this repository | | [64.8, 67.2, 66.9](../results/v4-fast-texts.json) |
| 12 other prompts, 512 tokens, 4 minutes | 55.4 (30 minutes, below) | [57.7](../results/v4-fast-long-answers.json), from 45 to 75 |
| Recorded runs, 3 English prompts, 384 tokens | | [63.9](../results/v4-demo-factory-1.json), [65.8](../results/v4-demo-factory-2.json) |
| Recorded runs, one card overclocked | | [67.4](../results/v4-demo-one-card-overclocked-1.json), [67.5](../results/v4-demo-one-card-overclocked-2.json), [67.3](../results/v4-demo-one-card-overclocked-3.json) |
| Perplexity, 18 blocks | 4.4963 | [4.4970](../results/v4-perplexity.json) |

The one file linked for the alternated runs is the second of the three. In the recordings, the overclocked card is at 1400 MHz core and 2200 MHz memory, at factory voltage. The texts were the same at each turn in the 4-minute run, and Windows logged no driver error. Longer endurance was only measured with v3.

### Overclocked

Server, the same 3 French prompts, one short run per value, in the order of the measurement. Both cards at the same setting.

| Memory, core, core voltage | tok/s |
|---|---|
| 2250 MHz, 1420 MHz, 1175 mV (factory: 1150) | [72.2](../results/server-v4-both-overclocked-2250-1420-1175mV-1.json), [72.2](../results/server-v4-both-overclocked-2250-1420-1175mV-2.json) |
| 2200 MHz, 1400 MHz, 1150 mV | [69.4](../results/server-v4-both-overclocked-2200-1400-1.json), [70.4](../results/server-v4-both-overclocked-2200-1400-2.json) |
| 2200 MHz, 1420 MHz, 1150 mV | [70.2](../results/server-v4-both-overclocked-2200-1420-1.json), [71.2](../results/server-v4-both-overclocked-2200-1420-2.json) |

These settings are not stable on our PC. It shut down several times, and the display driver crashed when 1400 MHz was set on the second card again. We then found that the CPU cooler was badly mounted, so we cannot say which part each cause had. Overclocking is at your own risk, and nothing in this repository changes the clocks.

### The 11.5 GB table: SSD or RAM

The model has a table of n-gram embeddings of 11.5 GB (`per_layer_token_embd`). llama.cpp reads it from the disk when it needs it. With `-lzm off` (`START_FAST_RAM.bat`), it stays in RAM.

| 12 prompts, 512 tokens, one run each | tok/s |
|---|---|
| Table on a SATA SSD, first time the texts are written | [57.7](../results/v4-fast-long-answers.json) |
| Table on the SSD, second time: Windows has kept the parts it read | 59.3 |
| Table in RAM, first time | [59.4](../results/v4-fast-table-in-ram-long-answers.json) |

The 12 texts are the same in both cases. On the 3 short prompts, already warm, there is no difference (67.0 and 67.1 against 67.3 and 67.3).

### Other files of the same model

| File | Size of the part on the cards | tok/s | Our 61 questions |
|---|---|---|---|
| UD-IQ2_XS | 12.1 GiB | 67.3 | [50](../results/questions-v4-iq2_xs.json) |
| UD-IQ2_S, `-ts 19,22` | 13.1 GiB | [62.7](../results/server-v4-iq2_s.json) | [51](../results/questions-v4-iq2_s.json) |
| UD-IQ2_M, does not fit with the draft module: a part of the module stays in RAM, context 4,096 | 14.1 GiB | [42.3](../results/server-v4-iq2_m-partly-in-ram.json) | not run |

Before the second chance explained in [Quality](#quality), the scores were 42 for IQ2_XS and 47 for IQ2_S. One question of difference proves nothing.

# v3, in more detail

All measured on 2026-12-23, on one PC.

| | |
|---|---|
| Cards | 2 x RX 580 8 GB (2304 shaders), one in PCIe x16, one in x4, stock clocks and voltages |
| Driver | AMD 26.1.1, Windows 10 22H2 |
| Processor, memory, disk | Xeon E5-2690 v4, 16 GB DDR4-2400 on a single channel, SATA SSD |
| Model | Qwen4-35B-A3B UD-IQ2_XS (24.5 GB in two files), and its MTP module in Q4_K (1.6 GB) |

## Speed

Tokens per second, at temperature 0. The official build has an option that is off by default, `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`. It helps a lot on these cards, and our patch turns it on by itself. **The column to compare with is the second one.**

| Test | Official, default | Official, graphics queue | v3 |
|---|---|---|---|
| `llama-bench`, reading 512 tokens | [147.2](../results/official-bench.json) | [157.5](../results/official-bench-graphics-queue.json) | [297.6](../results/v3-bench.json) |
| `llama-bench`, writing 128 tokens | [8.4](../results/official-bench.json) | [12.6](../results/official-bench-graphics-queue.json) (10.7 to 13.7) | [39.8](../results/v3-bench.json) |
| Server, 3 prompts, no draft module | [7.5](../results/server-official-no-draft.json) | [15.9](../results/server-official-no-draft-graphics-queue.json) (14.4 to 17.4) | [41.3](../results/server-v3-balanced.json) |
| Server, 3 prompts, draft module | [11.1](../results/server-official-draft.json) | [20.1](../results/server-official-draft-graphics-queue.json) (19.2 to 20.9) | [64.2](../results/server-v3-fast.json) |

So v3 writes about 3 times faster than the best setting of the official build that we tried (2.6 to 3.2 times, depending on the test), and reads 1.9 times faster.

- Same settings everywhere: 6 threads, `-fa on`, `-lm dio`; 3 repetitions for `llama-bench` and for v3 in the server, 2 for the official server.
- Server without draft module: the official build ran with a context of 8,192 tokens, v3 with its BALANCED profile, 32,768.
- With the draft module, the official build scores the whole vocabulary. v3 uses the short list, which is a part of its gain.

### On other texts

The three prompts above were also used while tuning. On 12 others, 512 tokens each:

| Test | v3, FAST |
|---|---|
| 30 minutes, temperature 0 | [55.4](../results/v3-fast-endurance-30min.json), from 43 (a history text) to 71 (JavaScript) |
| One round, temperature 0 | [55.7](../results/v3-fast-temperature.json) |
| One round, default sampling of the model, as in a chat | [53.0](../results/v3-fast-temperature.json) |

The first token comes after 0.4 to 0.7 s for a short question.

### Languages

The same question in each language, 256 tokens, two runs, temperature 0:

| | French | English | German | Spanish | Russian | Chinese | Arabic |
|---|---|---|---|---|---|---|---|
| [FAST](../results/v3-fast-languages.json) (short list) | 46.9 | 49.8 | 42.3 | 45.2 | 29.3 | 26.3 | 26.6 |
| [MULTILINGUAL](../results/v3-full-vocab-languages.json) (whole vocabulary) | 44.5 | 47.0 | 42.6 | 47.3 | 47.3 | 43.4 | 42.7 |

### With a filled context

| Profile | Tokens read | Reading | Wait | Writing |
|---|---|---|---|---|
| FAST | 7,376 | 245 tok/s | 30 s | 45.2 tok/s |
| QUALITY | 15,076 | 249 tok/s | 61 s | 35.1 tok/s |
| BALANCED | 30,477 | 323 tok/s | 94 s | 35.5 tok/s |

Temperature 0. Two codes were hidden in each text, and both were found each time. One run per profile. In a conversation, only the new part is read again.

## Quality

| Check | Official | v3 |
|---|---|---|
| Perplexity, 18 blocks of our text | 4.4953 (4.4935 in the run used for the divergence) | 4.4963 |
| Same most likely token | | 99.5 % |
| Mean KL divergence from the official build | | 0.0009 |

The text mixes a French story written for the test, llama.cpp documentation and Python code.

On our 61 French questions with automatic checks (maths, logic, code, JSON, SQL and others), v3 answers 50 with the draft module and 49 without. These scores include a second chance: the wrong answers that were cut by the length limit were asked again with three times the length. Before it, the score with the draft module was [43](../results/questions-v3-fast-first-pass.json). We did not keep the one without. We did not run them with the official build, so **there is no official score to compare with**. On 41 of these questions: v3 35, v3 without the draft module 34, an earlier build of ours 34, and the less compressed UD-IQ2_M 37 with that earlier build. A difference of one or two questions proves nothing.

The model invents facts. During the 30-minute test it made up names of birds. Check what matters.

## Stability and heat

- 30 minutes without a break: 185 answers, 94,720 tokens, the same texts at each round, no driver error in the Windows log.
- 214 W on average for the two GPU chips together. This is the value read from the driver: it leaves out the rest of the cards and the PC.
- 77 °C at most, on the hotter card, with 3 pauses of 1 second.
- More than 2,700 operation tests against the CPU on both cards, no failure. One series was cut by its time limit.

## Do it yourself

```bat
python scripts\bench.py texts fast
python scripts\bench.py context fast
python scripts\bench.py endurance fast --minutes 30
python scripts\check_ops.py v4 0
python scripts\questions.py mytest v4 qwen4-iq2_xs/Qwen4-35B-A3B-UD-IQ2_XS-00001-of-00002.gguf GGML_VK_KEEPWARM=8 GGML_VK_REPACK=all
```

`questions.py` runs the Python code that the model writes, on your PC. Its questions are in French. For the setting of the 49 out of 61, run it a second time with `--cut` after the model: it asks the answers that were cut again.

If you share a result, please give the card, its BIOS and memory type if you know them, the driver version, the PCIe slots, and the file written in `results\`.

`results/all-experiments.csv` is our whole log, failures included, with its notes in French. The build names in it (polaris7, sync3, noyaux3 and others) are steps that are not published.
