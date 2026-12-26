"""What a vibration analyst looks at: how spiky the signal is, and whether its envelope repeats at the
rate a damaged race or ball would strike."""

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
from scipy.signal import hilbert, resample_poly

RATE = 12_000  # everything is brought to this sampling rate
WINDOW = 4096
FAULTS = ["inner", "ball", "outer", "cage", "shaft"]


@dataclass(frozen=True)
class Bearing:
    balls: int
    ball_mm: float
    pitch_mm: float
    contact_deg: float = 0.0

    def orders(self) -> dict[str, float]:
        """Fault frequencies as multiples of the shaft speed."""
        ratio = self.ball_mm / self.pitch_mm * np.cos(np.radians(self.contact_deg))
        return {
            "inner": self.balls / 2 * (1 + ratio),
            "ball": self.pitch_mm / self.ball_mm * (1 - ratio**2),  # a marked ball strikes both races
            "outer": self.balls / 2 * (1 - ratio),
            "cage": (1 - ratio) / 2,
            "shaft": 1.0,
        }


# the two bearings of the rig the model learnt from
PRESETS = {"6205": Bearing(9, 7.94, 39.04), "6203": Bearing(8, 6.746, 28.5)}


def resample(x: np.ndarray, rate: float) -> np.ndarray:
    if rate == RATE:
        return np.asarray(x, float)
    step = Fraction(RATE / rate).limit_denominator(1000)
    return resample_poly(np.asarray(x, float), step.numerator, step.denominator)


def envelope_spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Frequencies (Hz) and how strongly the signal's outline repeats at each."""
    envelope = np.abs(hilbert(x - x.mean()))
    envelope -= envelope.mean()
    spectrum = np.abs(np.fft.rfft(envelope * np.hanning(len(x)))) * 2 / np.hanning(len(x)).sum()
    return np.fft.rfftfreq(len(x), 1 / RATE), spectrum


def shape(x: np.ndarray) -> dict[str, float]:
    x = x - x.mean()
    rms = float(np.sqrt(np.mean(x**2))) + 1e-12
    peak = float(np.abs(x).max())
    return {
        "rms": rms,
        "peak": peak,
        "crest": peak / rms,
        "kurtosis": float(np.mean((x / rms) ** 4)),
        "skewness": float(np.mean((x / rms) ** 3)),
        "impulse": peak / (float(np.abs(x).mean()) + 1e-12),
    }


def fault_peaks(x: np.ndarray, rpm: float, bearing: Bearing) -> dict[str, list[float]]:
    """For each fault, how far its first three harmonics stand above the floor (natural log of the ratio)."""
    hz, spectrum = envelope_spectrum(x)
    floor = np.median(spectrum) + 1e-12
    out = {}
    for name, order in bearing.orders().items():
        peaks = []
        for harmonic in (1, 2, 3):
            f = order * rpm / 60 * harmonic
            band = (hz > f * 0.97) & (hz < f * 1.03)
            peaks.append(float(np.log(spectrum[band].max() / floor)) if band.any() else 0.0)
        out[name] = peaks
    return out


def vector(x: np.ndarray, rpm: float, bearing: Bearing) -> list[float]:
    """Model inputs from WINDOW samples at RATE. Nothing in them depends on how loud the recording is."""
    measured = shape(x)
    peaks = fault_peaks(x, rpm, bearing)
    hz = np.fft.rfftfreq(len(x), 1 / RATE)
    power = np.abs(np.fft.rfft((x - x.mean()) * np.hanning(len(x)))) ** 2
    bands = np.array([power[(hz >= low) & (hz < low + 1000)].sum() for low in range(0, 6000, 1000)])
    spiky = [measured[k] for k in ("kurtosis", "skewness", "crest", "impulse")]
    return [*spiky, *(v for name in FAULTS for v in peaks[name]), *(bands / (bands.sum() + 1e-12))]


# Physics alone: a first harmonic this far above the floor (log ratio) means knocks repeating at a fault rate.
# Healthy rig recordings and plain noise with tones stay below 1.3.
KNOCKS = 2.0


def peak_column(part: str) -> int:
    """Where `vector` puts the first harmonic of this part's fault frequency."""
    return 4 + 3 * FAULTS.index(part)


def windows(x: np.ndarray) -> list[np.ndarray]:
    """Half-overlapping windows of WINDOW samples."""
    return [x[i : i + WINDOW] for i in range(0, len(x) - WINDOW + 1, WINDOW // 2)]
