"""Temperature and power of AMD cards on Windows (ADL, atiadlxx.dll), and a thermal guard.

Only the temperature of the GPU chip is read, not that of the memory or of the power circuits.
POLARIS_IGNORE_BUS=5,6 leaves out the adapters of these PCI buses (an integrated GPU for example)."""
import ctypes
import os
import statistics
import threading
import time

CORE_LIMIT = 80  # degrees C: the process is stopped


class Sensors:
    """One entry per PCI bus. The power is that of the GPU chip, not of the whole card."""

    def __init__(self):
        self.adl = ctypes.CDLL("atiadlxx.dll")
        self._keep, self.ctx = [], ctypes.c_void_p()
        self._alloc_cb = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_int)(self._alloc)
        self.adl.ADL2_Main_Control_Create(self._alloc_cb, 1, ctypes.byref(self.ctx))
        n = ctypes.c_int()
        self.adl.ADL2_Adapter_NumberOfAdapters_Get(self.ctx, ctypes.byref(n))
        size = 1572  # sizeof(AdapterInfo) on Windows
        buf = ctypes.create_string_buffer(size * n.value)
        self.adl.ADL2_Adapter_AdapterInfo_Get(self.ctx, buf, len(buf))
        ignored = {int(x) for x in os.environ.get("POLARIS_IGNORE_BUS", "").split(",") if x.strip()}
        self.index, self.names = {}, {}
        for i in range(n.value):
            raw = buf.raw[i * size:(i + 1) * size]
            bus = int.from_bytes(raw[264:268], "little")
            if bus not in ignored:
                self.index.setdefault(bus, int.from_bytes(raw[4:8], "little"))
                self.names.setdefault(bus, raw[280:536].split(b"\0")[0].decode("latin1"))

    def _alloc(self, n):
        b = ctypes.create_string_buffer(n)
        self._keep.append(b)
        return ctypes.addressof(b)

    def read(self):
        out = {}
        for bus, i in self.index.items():
            t, w, p = ctypes.c_int(), ctypes.c_int(), (ctypes.c_int * 64)()
            r = self.adl.ADL2_OverdriveN_Temperature_Get(self.ctx, i, 1, ctypes.byref(t))
            self.adl.ADL2_Overdrive6_CurrentPower_Get(self.ctx, i, 0, ctypes.byref(w))
            self.adl.ADL2_OverdriveN_PerformanceStatus_Get(self.ctx, i, p)
            out[bus] = dict(temp=t.value // 1000 if r == 0 else None, watts=w.value / 256, core=p[0] // 100, mem=p[1] // 100, load=p[6])
        return out


class Guard(threading.Thread):
    """Samples every second and kills the process at CORE_LIMIT."""

    def __init__(self, proc):
        super().__init__(daemon=True)
        self.proc, self.sensors, self.samples, self.hot, self.stop = proc, Sensors(), [], False, threading.Event()

    def run(self):
        while not self.stop.wait(1.0):
            r = self.sensors.read()
            self.samples.append((time.time(), r))
            if any((v["temp"] or 0) >= CORE_LIMIT for v in r.values()):
                self.hot = True
                self.proc.kill()
                return

    def summary(self):
        temps = [v["temp"] or 0 for _, r in self.samples for v in r.values()]
        busy = [sum(v["watts"] for v in r.values()) for _, r in self.samples if any(v["load"] > 20 for v in r.values())]
        return dict(temp_max=max(temps, default=0), power_avg_w=round(statistics.mean(busy), 1) if busy else 0)


def cool(target=60, timeout=120):
    s, t0 = Sensors(), time.time()
    while time.time() - t0 < timeout and any((v["temp"] or 0) > target for v in s.read().values()):
        time.sleep(2)


if __name__ == "__main__":
    s = Sensors()
    for bus, v in sorted(s.read().items()):
        print(f"bus {bus} ({s.names[bus]}): {v}")
