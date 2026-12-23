"""Starts the local server of a profile of profiles.json.

usage: launch.py <profile> [--port 8080] [--ctx N] [--no-sensors] [--test]

  --no-sensors   run without temperature control (needed on anything but Windows + AMD; then watch the cards yourself)
  --test         ask two questions, print the speed, and stop

The server only listens on 127.0.0.1. With sensors, it is paused at 77 C, resumed at 70 C, and stopped at 80 C."""
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(os.path.abspath(__file__)).parent.parent  # no resolve(): keeps a short subst drive
PAUSE, RESUME = 77, 70
BLIND = 30  # seconds without a readable temperature before the server is stopped
EXE = ".exe" if os.name == "nt" else ""
WARMUP = ["Count from 1 to 60 in words.", "Write a Python function that sorts a list by insertion, with comments.",
          "Return a JSON array of five cities with name and population."]


def load_profile(name):
    j = json.loads((ROOT / "profiles.json").read_text(encoding="utf-8"))
    if name not in j["profiles"]:
        raise SystemExit(f"Unknown profile: {name}. Available: {', '.join(j['profiles'])}")
    c = dict(j["profiles"][name])
    c["build"] = c.get("build", j["build"])
    return c


def command(c, port, ctx=None):
    """Command line and environment of the server of a profile."""
    root = ROOT.as_posix().rstrip("/")
    args = [a.replace("{ROOT}", root) for a in c["args"]]
    if ctx:
        args[args.index("-c") + 1] = str(ctx)
    exe, model = ROOT / "builds" / c["build"] / f"llama-server{EXE}", ROOT / "models" / c["model"]
    missing = [str(p) for p in [exe, model, *(Path(a) for a in args if a.endswith((".gguf", ".json")))] if not p.exists()]
    if missing:
        raise SystemExit("Missing files (see README.md):\n  " + "\n  ".join(missing))
    # --cors-origins localhost: a web page open in the browser cannot use the server, only its own chat page can
    # -cram / -ctxcp: up to 3 GB of RAM for past conversations, 8 checkpoints of 68 MB each; -lm dio: do not fill the RAM with the file
    cmd = [str(exe), "-m", str(model), "--host", "127.0.0.1", "--port", str(port), "-ngl", "99", "-lm", "dio", "-sm", "layer", "-np", "1",
           "-cram", "3072", "-ctxcp", "8", "--cors-origins", "localhost", "-a", "qwen4-35b-a3b", *args]
    env = dict(os.environ)
    for k, v in c["env"].items():
        env.setdefault(k, v.replace("{ROOT}", root))
    return cmd, env


def http(port, path, body=None, timeout=900):
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(body).encode() if body else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.load(f)


def chat(port, question, n, **k):
    k.setdefault("chat_template_kwargs", {"enable_thinking": False})
    return http(port, "/v1/chat/completions", dict(messages=[{"role": "user", "content": question}], max_tokens=n, temperature=0, cache_prompt=False, **k))


def free_port(port):
    for p in range(port, port + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    raise SystemExit("No free port.")


def start(c, port, log_name, ctx=None):
    """Starts the server and waits until the model is loaded."""
    cmd, env = command(c, port, ctx)
    (ROOT / "logs").mkdir(exist_ok=True)
    log = ROOT / "logs" / log_name
    with open(log, "w", encoding="utf-8") as f:
        p = subprocess.Popen(cmd, stdout=f, stderr=f, env=env, cwd=os.path.dirname(cmd[0]))
    t0 = time.time()
    try:
        while True:
            if p.poll() is not None:
                text = log.read_text(encoding="utf-8", errors="replace")
                hint = "\nNot enough video memory: close the programs that use the cards, or use a smaller context (--ctx)." \
                    if "OutOfDeviceMemory" in text or "failed to allocate" in text else ""
                raise SystemExit(f"The server stopped (code {p.returncode}). Log: {log}\n" + "\n".join(text.splitlines()[-6:]) + hint)
            try:
                if http(port, "/health", timeout=2).get("status") == "ok":
                    return p, time.time() - t0
            except OSError:
                pass
            if time.time() - t0 > 600:
                raise SystemExit(f"The model is not ready after 10 minutes. Log: {log}")
            time.sleep(0.5)
    except BaseException:
        p.kill()
        raise


def suspend(p, on):
    """Freezes or resumes the server process: the cards finish the work that was sent, then wait."""
    f = ctypes.windll.ntdll.NtSuspendProcess if on else ctypes.windll.ntdll.NtResumeProcess
    f.argtypes, f.restype = [ctypes.c_void_p], ctypes.c_long
    return f(int(p._handle)) == 0


def watch(p, sensors):
    """Until the server ends: pause when hot, kill it at the limit or when the temperature cannot be read. The reason goes to p.stopped."""
    from sensors import CORE_LIMIT
    seen, frozen = time.time(), None

    def stop(why):
        p.stopped = why
        p.kill()
        print("STOP: " + why, flush=True)

    try:
        while p.poll() is None:
            try:
                t = [v["temp"] for v in sensors.read().values()]
            except Exception:
                t = []
            if t and all(t):
                seen = time.time()
            elif time.time() - seen > BLIND:
                return stop(f"no readable temperature for {BLIND} s.")
            hot = max((x or 0 for x in t), default=0)
            if hot >= CORE_LIMIT:
                return stop(f"a card reached {hot} C (limit {CORE_LIMIT} C).")
            if frozen is None and hot >= PAUSE and suspend(p, True):
                frozen = time.time()
                print(f"PAUSE: a card is at {hot} C. Automatic resume at {RESUME} C.", flush=True)
            elif frozen is not None and t and all(t) and hot <= RESUME and suspend(p, False):
                print(f"Resumed after {time.time() - frozen:.0f} s.", flush=True)
                frozen = None
            time.sleep(0.5)
    finally:
        if frozen is not None:
            suspend(p, False)


def main():
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        raise SystemExit(__doc__)

    def value(name, default):
        return int(a[a.index(name) + 1]) if name in a else default

    c, port, sensors = load_profile(a[0]), free_port(value("--port", 8080)), None
    if "--no-sensors" not in a:
        try:
            from sensors import CORE_LIMIT, Sensors
            sensors = Sensors()
            r = sensors.read()
        except Exception as e:
            raise SystemExit(f"Temperature sensors not available ({e}). To run without them, at your own risk: --no-sensors")
        blind = {b: sensors.names[b] for b, v in r.items() if not v["temp"]}
        if not r or blind:
            raise SystemExit(f"Temperature not readable: {blind or 'no AMD card found'} (PCI bus: name).\nIf the model does not use this card, leave it out: "
                             f"set POLARIS_IGNORE_BUS={','.join(map(str, blind))}\nTo run without any temperature control, at your own risk: --no-sensors")
        t = [v["temp"] for v in r.values()]
        if max(t) >= CORE_LIMIT:
            raise SystemExit("A card is too hot to start.")
    print(f"Profile {a[0]}: {c['note']}\nLoading the model (about 1 minute, more the first time)...", flush=True)
    p, load = start(c, port, f"server-{a[0]}.log", value("--ctx", None))
    if sensors:
        threading.Thread(target=watch, args=(p, sensors), daemon=True).start()
    try:
        print(f"Loaded in {load:.0f} s. Preparing the cards...", flush=True)
        for q in WARMUP:
            chat(port, q, 48)
        print(f"Ready.\n\n  Chat:       http://127.0.0.1:{port}\n  OpenAI API: http://127.0.0.1:{port}/v1\n\nClose this window or press Ctrl+C to stop.", flush=True)
        if "--test" in a:
            print("TEST answer:", chat(port, "In one sentence, what is the capital of Australia?", 64)["choices"][0]["message"]["content"].strip())
            print(f"TEST {chat(port, 'Explain photosynthesis in two paragraphs.', 192)['timings']['predicted_per_second']:.1f} tok/s", flush=True)
        else:
            while p.poll() is None:  # short waits, so that Ctrl+C works
                time.sleep(0.5)
            print(f"The server stopped (code {p.returncode}).")
    except KeyboardInterrupt:
        print("Stopping.")
    except OSError as e:
        raise SystemExit(f"The server stopped: {getattr(p, 'stopped', e)}")
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()


if __name__ == "__main__":
    main()
