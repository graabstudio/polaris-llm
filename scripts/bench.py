"""Measures a profile through the real server. Raw results go to results/local-*.json.

usage: bench.py texts <profile> [--runs 3]             3 fixed prompts, 192 tokens each
       bench.py context <profile> [--ctx N]            fills more than 90 % of the context, two codes to find in it
       bench.py endurance <profile> [--minutes 30]     12 other prompts, 512 tokens each, in a loop

Windows + AMD only: a card at 80 C stops the measurement, and what was measured is kept. Temperature 0. Run nothing else on the cards meanwhile."""
import http.client
import json
import statistics
import sys
import threading
import time

import launch
from sensors import Guard, Sensors, cool

PORT = 8097
LOST = (OSError, http.client.HTTPException)
TEXTS = dict(
    code="Écris une classe Python complète `LRUCache` avec get, put, une limite de taille, des commentaires et cinq tests unitaires.",
    prose="Explique en français, en plusieurs paragraphes, pourquoi le ciel est bleu et pourquoi les couchers de soleil sont rouges.",
    json="Renvoie un tableau JSON de 8 villes françaises avec les clés nom, region, population et code_postal.")
OTHERS = dict(
    letter="Écris une lettre de motivation pour un poste de technicien de maintenance dans une usine agroalimentaire.",
    history="Raconte l'histoire du canal du Midi, de sa conception à aujourd'hui, en plusieurs paragraphes.",
    recipe="Donne une recette détaillée de blanquette de veau pour six personnes, avec les temps et les erreurs à éviter.",
    law="Explique à un particulier comment fonctionne le préavis quand on quitte un logement loué vide en France.",
    python="Écris un script Python qui surveille un dossier et range les nouveaux fichiers par extension, avec journal et gestion des erreurs.",
    javascript="Écris en JavaScript une fonction debounce et une fonction throttle, avec des exemples d'utilisation dans une page web.",
    sql="Conçois un schéma SQL pour une bibliothèque (livres, membres, prêts) et écris cinq requêtes utiles commentées.",
    cpp="Écris en C++17 une file de priorité générique à base de tas binaire, avec un petit programme de test.",
    english="Explain how a refrigerator works, step by step, for a curious teenager.",
    json="Renvoie un tableau JSON de douze oiseaux d'Europe avec nom, nom_latin, envergure_cm, habitat et migrateur.",
    table="Compare en tableau Markdown six types d'isolants pour une maison ancienne, puis conclus.",
    summary="Explique les causes de la crise financière de 2008, puis résume-les en cinq points.")


class Server:
    def __init__(self, profile, ctx=None):
        if launch.free_port(PORT) != PORT:
            raise SystemExit(f"Port {PORT} is in use: another measurement may be running.")
        cool()
        self.c = launch.load_profile(profile)
        self.ctx = ctx or int(self.c["args"][self.c["args"].index("-c") + 1])
        self.p, self.load = launch.start(self.c, PORT, f"bench-{profile}.log", ctx)
        self.guard = Guard(self.p)
        self.guard.start()
        threading.Thread(target=launch.watch, args=(self.p, Sensors()), daemon=True).start()
        for q in launch.WARMUP:
            launch.chat(PORT, q, 64)

    def why(self, e):
        """Reason of a failed request, or raises it again if the server still runs."""
        time.sleep(1)
        if self.p.poll() is None:
            raise e
        return getattr(self.p, "stopped", None) or ("a card is too hot" if self.guard.hot else f"the server stopped (code {self.p.returncode})")

    def close(self):
        self.guard.stop.set()
        self.p.kill()
        self.p.wait()


def one(q, n):
    r = launch.chat(PORT, q, n)
    t = r["timings"]
    return dict(n=t["predicted_n"], ms=t["predicted_ms"], tok_s=round(t["predicted_per_second"], 2), first_token_ms=round(t["prompt_ms"]),
                accepted=t.get("draft_n_accepted"), drafted=t.get("draft_n"), text=r["choices"][0]["message"]["content"])


def total(rows):
    return 1000 * sum(r["n"] for r in rows) / sum(r["ms"] for r in rows)


def texts(profile, runs):
    s, out, stopped = Server(profile), [], None
    try:
        for k in range(runs):
            rows = {}
            out.append(rows)
            for name, q in TEXTS.items():
                rows[name] = one(q, 192)
            print(f"run {k + 1}: {total(rows.values()):.1f} tok/s |", " ".join(f"{n}={r['tok_s']}" for n, r in rows.items()), flush=True)
    except LOST as e:
        stopped = s.why(e)
    finally:
        s.close()
    v = [total(r.values()) for r in out if len(r) == len(TEXTS)]  # complete runs only
    if v:
        print(f"median {statistics.median(v):.1f} tok/s (min {min(v):.1f}, max {max(v):.1f}) |", s.guard.summary())
    return dict(runs=out, stopped=stopped, sensors=s.guard.summary())


def context(profile, ctx):
    s = Server(profile, ctx)
    try:
        words = launch.http(PORT, "/tokenize", {"content": "The river was calm that morning, and the old boat moved slowly between the reeds while the village woke up. "})["tokens"]
        want = int(s.ctx * 0.94) - 420
        t = (words * (want // len(words) + 1))[:want]
        a, b = want // 12, int(want * 0.6)

        def text(x):
            return launch.http(PORT, "/detokenize", {"tokens": x})["content"]

        q = (text(t[:a]) + "\n\nNOTE: the code of the blue safe is 48213.\n\n" + text(t[a:b]) + "\n\nNOTE: the code of the red safe is 90577.\n\n" + text(t[b:]) +
             "\n\nQuestion: what are the codes of the blue safe and of the red safe? Give the two codes first, then describe this document in two paragraphs.")
        r = launch.chat(PORT, q, 256)
    finally:
        s.close()
    x, answer = r["timings"], r["choices"][0]["message"]["content"]
    out = dict(ctx=s.ctx, read=x["prompt_n"], filled=round(x["prompt_n"] / s.ctx, 3), reading_tok_s=round(x["prompt_per_second"], 1), wait_s=round(x["prompt_ms"] / 1000, 1),
               writing_tok_s=round(x["predicted_per_second"], 1), codes_found=("48213" in answer, "90577" in answer), sensors=s.guard.summary())
    print(out)
    return dict(out, answer=answer)


def endurance(profile, minutes):
    s, rows, t0, turn, stopped = Server(profile), [], time.time(), 0, None
    try:
        while time.time() - t0 < 60 * minutes:
            turn += 1
            for name, q in OTHERS.items():
                if time.time() - t0 >= 60 * minutes:
                    break
                r = dict(one(q, 512), name=name, turn=turn, t=round(time.time() - t0), temps=[v["temp"] for v in s.guard.samples[-1][1].values()])
                rows.append(r)
                print(f"{r['t']:5} s  turn {turn}  {name:10} {r['tok_s']:5.1f} tok/s  {r['temps']} C", flush=True)
    except LOST as e:
        stopped = s.why(e)
    finally:
        s.close()
        first = {}
        for r in rows:
            first.setdefault(r["name"], r["text"])
        changed = [(r["turn"], r["name"]) for r in rows if r["text"] != first[r["name"]]]
        if rows:
            print(f"{len(rows)} answers, {sum(r['n'] for r in rows)} tokens, {total(rows):.1f} tok/s; answers that changed between turns: {changed};", s.guard.summary())
    return dict(rows=rows, stopped=stopped, sensors=s.guard.summary())


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ("texts", "context", "endurance"):
        raise SystemExit(__doc__)

    def value(name, default):
        return float(a[a.index(name) + 1]) if name in a else default

    if a[0] == "texts":
        d = texts(a[1], int(value("--runs", 3)))
    elif a[0] == "context":
        d = context(a[1], int(value("--ctx", 0)) or None)
    else:
        d = endurance(a[1], value("--minutes", 30))
    c = launch.load_profile(a[1])
    f = launch.ROOT / "results" / f"local-{a[0]}-{a[1]}-{time.strftime('%Y%m%d-%H%M')}.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps(dict(profile=a[1], build=c["build"], args=c["args"], env=c["env"], **d), indent=1, ensure_ascii=False), encoding="utf-8")
    print("saved:", f.name)
    if d.get("stopped"):
        raise SystemExit(f"NOT FINISHED: {d['stopped']}")


if __name__ == "__main__":
    main()
