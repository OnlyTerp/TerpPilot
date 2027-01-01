"""Optional rumble reduction for 16 kHz mono microphone PCM, without framing delay."""
import math
import threading

import numpy as np

RATE = 16000
CUTOFF_HZ = 90.0


class _BiquadHPF:
    """Second-order Butterworth high-pass with two samples of filter state."""

    _BLOCK = 512

    def __init__(self, fc: float = CUTOFF_HZ, rate: int = RATE):
        if not 0 < fc < rate / 2 or not math.isfinite(rate):
            raise ValueError("Invalid high-pass frequency")
        k = math.tan(math.pi * fc / rate)
        root = math.sqrt(2) * k
        gain = 1 / (1 + root + k * k)
        self.b0, self.b1, self.b2 = gain, -2 * gain, gain
        self.a1 = 2 * (k * k - 1) * gain
        self.a2 = (1 - root + k * k) * gain

        # The two initial states contribute the same response one sample apart.
        # A block's own input contributes its convolution with the impulse response.
        basis = np.empty(self._BLOCK + 1)
        basis[0:2] = 0, 1
        for i in range(2, len(basis)):
            basis[i] = -self.a1 * basis[i - 1] - self.a2 * basis[i - 2]
        self._basis = basis
        self._impulse = np.convolve(basis[1:], (self.b0, self.b1, self.b2))[:self._BLOCK]
        self.reset()

    def reset(self):
        self._s1 = self._s2 = 0.0

    def process(self, samples: np.ndarray) -> np.ndarray:
        x = np.asarray(samples, dtype=np.float64)
        if x.ndim != 1 or not np.isfinite(x).all():
            raise ValueError("Expected finite mono samples")
        out = np.empty_like(x)
        s1, s2 = self._s1, self._s2
        for start in range(0, len(x), self._BLOCK):
            block = x[start:start + self._BLOCK]
            n = len(block)
            y = np.convolve(block, self._impulse[:n])[:n]
            y += s1 * self._basis[1:n + 1] + s2 * self._basis[:n]
            out[start:start + n] = y

            # Transposed direct form II, including a one-sample final block.
            if n > 1:
                s2 = self.b2 * block[-2] - self.a2 * y[-2]
            s1 = self.b1 * block[-1] - self.a1 * y[-1] + s2
            s2 = self.b2 * block[-1] - self.a2 * y[-1]
        if not (np.isfinite(out).all() and math.isfinite(s1) and math.isfinite(s2)):
            raise ValueError("Non-finite high-pass result")
        self._s1, self._s2 = s1, s2
        return out


class MicFilter:
    """One filter per input. Leave disabled and incomplete packets untouched."""

    def __init__(self, enabled: bool = False):
        self._lock = threading.Lock()
        self._filter = _BiquadHPF()
        self._enabled = enabled is True

    def configure(self, enabled: bool = False):
        with self._lock:
            if type(enabled) is bool and enabled != self._enabled:
                self._filter.reset()
                self._enabled = enabled

    def reset(self):
        with self._lock:
            self._filter.reset()

    def clean(self, data: bytes) -> bytes:
        with self._lock:
            if not self._enabled or not isinstance(data, bytes) or not data or len(data) % 2:
                return data
            samples = np.frombuffer(data, dtype="<i2")
            filtered = self._filter.process(samples)
            return np.rint(np.clip(filtered, -32768, 32767)).astype("<i2").tobytes()
