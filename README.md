# Qwen4-35B on two RX 580: about 3 times faster in llama.cpp

[Version française](README.fr.md)

A patch for [llama.cpp](https://github.com/ggml-org/llama.cpp) (b13638) that speeds up its Vulkan backend on our two RX 580 8 GB, old AMD cards of the Polaris family. Qwen4-35B-A3B, compressed to 2 bits, writes at about **67 tokens per second on short prompts and 58 on longer answers**, at factory clocks, under Windows 10. Used, such a card sells for about $65.

[![The result screen: 65.8 tokens per second on average](media/factory-clocks.jpg)](media/factory-clocks.mp4)

*Recorded live, not sped up: [factory clocks, 65.8 tok/s](media/factory-clocks.mp4) and [one card overclocked, 67.5 tok/s](media/one-card-overclocked.mp4). The speed on screen is the one that `llama-server` reports.*

> [!NOTE]
> This is a proof of concept, measured on **one PC**, with **one model**. The code was written and tested by an AI (Claude) driven by a person. It is not affiliated with AMD, Qwen or llama.cpp. If you have a Polaris card, your measurements are welcome, good or bad.

## Results

Tokens per second, same model, temperature 0:

| Test | Official b13638 | Official, graphics queue on | This patch |
|---|---|---|---|
| Writing, `llama-bench` | 8.4 | 12.6 | **39.8** |
| Reading, `llama-bench` | 147 | 157 | **298** |
| Writing in the server, 3 short prompts, draft module | 11.1 | 20.1 | **67.3** |

The last cell is v4, the version published here. The two `llama-bench` cells are from v3, the version before it.

The middle column is the official build with `GGML_VK_ALLOW_GRAPHICS_QUEUE=1`, an option that is off by default. **If you only want an easy gain, set it: you do not need this patch for that.**

The draft module is a small extra module that guesses the next words. The model then checks them, so the text stays its own. In the last row, this patch also uses a short list of words for this module, which the official build does not have.

The three short prompts were also used while tuning. On 12 other prompts, with answers of 512 tokens, the average was **57.7 tokens per second**, from 45 to 75 depending on the text. With the usual settings of a chat, not at temperature 0, v3 lost about 5 %.

**With an overclock:** one card at 1400 MHz core and 2200 MHz memory, at factory voltage, gave 68.5 tok/s on the short prompts. With **both** cards overclocked, short runs gave [69.4 to 71.2](docs/results.md#overclocked), and **72.2 at best**. That is a demonstration, not a daily setting: the driver crashed later with both cards at 1400 MHz, on a PC whose CPU cooler was also badly mounted.

The quality did not change in our tests: perplexity 4.4970, against 4.4953 for the official build, less than the measurement error.

Protocol, other tests and raw files: [docs/results.md](docs/results.md).

## Limits

- **Long conversations are slower:** 45 tok/s after 7,400 tokens, 35 after 15,000 (measured with v3).
- **Not everything is in video memory.** Every layer runs on the cards, but the model also has a table of 11.5 GB that stays outside of them, on the SSD or in RAM.
- **The 2-bit model invents facts.** That comes from its compression, not from this patch. Check what matters.
- **Heat.** Our hotter card reached 77 °C under continuous load. The launcher pauses at 77 °C and stops at 80 °C. It only reads the temperature of the GPU chip, not that of the memory or of the power circuits.
- **The cards are full:** the model takes about 7 of the 8 GB of each. Close games and other programs that use them first.
- **Not tested:** other cards, Linux, and other models. There are only [early tests](docs/what-did-not-work.md) with Qwen3.5-4B.

## Use it

You need:

- Windows 10 or 11, and two 8 GB Polaris cards (RX 470, 480, 570 or 580; only the RX 580 was tested);
- a processor with AVX2 (Intel since 2013, AMD Ryzen) and 16 GB of RAM;
- 30 GB free on an SSD. The first model file (13 GB) goes in the cards. The second (11.5 GB) is a table that llama.cpp reads from the disk when it needs it. We did not try a hard disk;
- Python 3.11 or later.

Put the folder in a short path such as `C:\polaris`.

1. **Build.** Install git, CMake, Ninja and the [Vulkan SDK](https://vulkan.lunarg.com/), and extract [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) somewhere. Then:

   ```bat
   set LLVM_MINGW=C:\llvm-mingw
   build.bat
   ```

   It downloads llama.cpp b13638, applies the patch and builds it. No program is provided ready to run.

2. **Download the model** (26 GB, from [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)):

   ```bat
   python scripts\download_models.py
   ```

3. **Start** one of these, and wait for "Ready":

   | File | For | Writing speed |
   |---|---|---|
   | `START_FAST.bat` | French, English, code, JSON | 58 to 67 tok/s |
   | `START_FAST_RAM.bat` | the same, for PCs with 32 GB of RAM: +3 % on new texts | 59 to 67 tok/s |
   | `START_MULTILINGUAL.bat` | other languages | 43 to 47 tok/s |
   | `START_QUALITY.bat` | the model thinks before it answers | same engine as FAST |
   | `START_BALANCED.bat` | long documents, up to 32,768 tokens | 41 tok/s, 35 when it is full |

   Chat at `http://127.0.0.1:8080`, or point an OpenAI-compatible program to `http://127.0.0.1:8080/v1`. The server is only reachable from the same PC, and it refuses requests from other web pages.

**More than two graphics devices?** The profiles use Vulkan devices 0 and 1. If your PC also has an integrated GPU or a third card, find the numbers of the two cards with `vulkaninfo --summary`, then for example `set GGML_VK_VISIBLE_DEVICES=1,2` before you start.

To use the patch alone, take [patches/polaris-v4-b13638.patch](patches/polaris-v4-b13638.patch). [docs/how-it-works.md](docs/how-it-works.md) explains it and lists its main switches.

## What is inside

| Folder | Content |
|---|---|
| `patches/` | the patch, and a prototype where both cards work at the same time (+6 %, not in the server) |
| `docs/` | [results](docs/results.md), [how it works](docs/how-it-works.md), [what did not work](docs/what-did-not-work.md), [two-card prototype](docs/two-gpu-prototype.md) |
| `scripts/` | launcher with thermal pause, benchmarks, checks |
| `results/` | raw measurements |
| `media/` | screen recordings |
| `vocab/` | token list of the draft module (French, English, code) |

## Credits and license

MIT, see [LICENSE](LICENSE). This work stands on llama.cpp and on ideas and code from other contributors: see [CREDITS.md](CREDITS.md).
