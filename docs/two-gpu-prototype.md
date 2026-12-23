# Two cards at the same time (prototype)

In the normal mode, the model is split by layers and the cards take turns: card 0, then card 1. The prototype keeps two small batches in flight. While card 1 finishes batch *k*, card 0 already starts batch *k+1*, built from draft tokens that are not verified yet.

It is a test program, not a server mode. [`patches/two-gpu-prototype.patch`](../patches/two-gpu-prototype.patch) applies on top of the main patch. The comments and messages of the test program are in French.

## Result

12 prompts of 192 tokens at temperature 0: the 3 reference prompts and 9 of our test questions. They are not the 12 of the 30-minute test.

| | tok/s |
|---|---|
| Server v3 | 62.3 |
| Prototype | **66.0** (+6 %) |

All 12 texts are faster, by 2 to 15 %, with the same tokens. The gain is small because a draft token refused by card 1 wastes the work of card 0.

## Why the rollback is the hard part

This model has recurrent layers. When a token is refused, card 0 has already updated their state with a wrong token, and that state cannot be cut like an ordinary attention cache. The prototype copies the state of card 0 (76 tensors, 34.3 MiB) before each speculative batch, and puts it back after a refusal.

How it was checked, by comparing every batch bit by bit with the normal computation:

- 1,500 batches up to position 2,811, with 346 refusals: identical ([log](../results/two-gpu/rollback-exact.txt)).
- With the state deliberately not restored: 198 of 200 batches differ, so the test does see the error ([log](../results/two-gpu/rollback-broken-state.txt)).
- With the counters deliberately not restored: the run stops with an error ([log](../results/two-gpu/rollback-broken-counters.txt)).

## What is missing

- **Heat.** With both cards busy, the hottest reached our 78 °C stop in less than 4 minutes. Without better cooling, pauses would eat a part of the gain.
- **The server.** We estimate about 700 lines. Four cases would give a wrong text without any error if they were forgotten: ignoring a failed `seq_rm`, `n_probs` reading the results of the next batch, a card lost during a batch, and a next batch that fails halfway.
- **Everything but greedy sampling.** Only temperature 0 was tested, with one conversation.
