"""Sintetiza el tema «Vetas de luz» y los dos efectos con la biblioteca estándar."""

import math
import sys
import wave
from array import array
from functools import lru_cache
from pathlib import Path
from random import Random

OUT = Path(__file__).resolve().parents[1] / "assets" / "audio"
RATE = 44100
BEAT = 60 / 120
BAR = 4 * BEAT
TAU = math.tau

# Raíz del bajo y notas del arpegio, en números MIDI.
CHORDS = {
    "Dm": (38, (62, 65, 69, 76)),
    "Bb": (34, (58, 65, 69, 74)),
    "F":  (41, (60, 65, 69, 72)),
    "C":  (36, (60, 64, 67, 74)),
    "Gm": (31, (58, 62, 67, 69)),
    "Am": (33, (60, 64, 69, 72)),
    "A7": (33, (61, 64, 67, 69)),
}

# Compás, posición en semicorcheas, altura, duración en semicorcheas.
HOOK = [(0, 74, 3), (3, 77, 1), (4, 81, 3), (8, 79, 2), (10, 77, 2), (13, 72, 2)]
SCORE = [
    ("Dm", HOOK),
    ("Bb", [(0, 74, 5), (6, 69, 2), (8, 72, 2), (10, 74, 3), (14, 77, 2)]),
    ("F",  [(0, 76, 3), (3, 77, 1), (4, 81, 3), (8, 84, 3), (12, 81, 2), (14, 77, 2)]),
    ("C",  [(0, 79, 6), (8, 76, 3), (12, 72, 2), (14, 69, 2)]),
    ("Dm", HOOK),
    ("Bb", [(0, 74, 4), (5, 77, 1), (6, 79, 2), (8, 81, 4), (14, 77, 2)]),
    ("Gm", [(0, 79, 3), (4, 74, 2), (6, 70, 2), (9, 74, 2), (12, 77, 3)]),
    ("A7", [(0, 76, 5), (6, 73, 2), (8, 69, 4), (14, 76, 2)]),
    ("Bb", [(0, 77, 3), (3, 79, 1), (4, 81, 3), (8, 84, 2), (10, 81, 2), (13, 77, 2)]),
    ("C",  [(0, 79, 4), (6, 76, 2), (8, 79, 3), (12, 84, 3)]),
    ("Dm", [(0, 86, 5), (6, 84, 2), (8, 81, 3), (12, 77, 2), (14, 79, 2)]),
    ("Am", [(0, 81, 6), (8, 76, 3), (13, 72, 2)]),
    ("Bb", HOOK),
    ("Gm", [(0, 74, 4), (6, 70, 2), (8, 74, 2), (10, 77, 2), (12, 79, 4)]),
    ("A7", [(0, 81, 3), (3, 79, 1), (4, 76, 3), (8, 73, 3), (12, 69, 3)]),
    ("A7", [(0, 76, 6), (8, 69, 2), (11, 72, 1), (12, 73, 3)]),
]


@lru_cache(maxsize=None)
def tone(voice, note, seconds):
    """Osciladores con armónicos limitados y envolventes suaves en ambos extremos."""
    omega = TAU * 440 * 2 ** ((note - 69) / 12)
    samples = array("f")
    length = round(RATE * seconds)
    for i in range(length):
        t = i / RATE
        p = omega * t
        if voice == "lead":
            p += 0.08 * math.sin(TAU * 5 * t)
            v = math.sin(p) + 0.25 * math.sin(3*p) + 0.12 * math.sin(5*p)
            v *= 0.52 + 0.48 * math.exp(-8*t)
        elif voice == "bass":
            v = (math.sin(p) + 0.31 * math.sin(2*p) - 0.13 * math.sin(3*p)) * math.exp(-3*t)
        elif voice == "bell":
            v = (math.sin(p) + 0.38 * math.sin(2.01*p) + 0.14 * math.sin(4*p)) * math.exp(-11*t)
        else:
            v = (math.sin(p) + 0.30 * math.sin(2*p) + 0.15 * math.sin(4*p)) * math.exp(-9*t)
        samples.append(v * min(1, t / 0.005, (length-1-i) / (RATE * 0.035)))
    return samples


def drum(kind):
    rng = Random(42)
    samples = array("f")
    last = 0.0
    for i in range(round(RATE * 0.22)):
        t = i / RATE
        noise = rng.uniform(-1, 1)
        if kind == "kick":
            v = math.sin(TAU * (54*t + 2.2*(1-math.exp(-45*t)))) * math.exp(-21*t)
        elif kind == "snare":
            v = (0.46 * math.sin(TAU*185*t) + noise) * math.exp(-27*t)
        else:
            v = (noise - last) * math.exp(-62*t)
        samples.append(v * min(1, t / 0.001, (0.22-t) / 0.015))
        last = noise
    return samples


class Mix:
    def __init__(self, seconds):
        self.frames = round(seconds * RATE)
        self.data = array("f", [0]) * (2 * self.frames)

    def add(self, start, sound, gain, pan=0.0):
        # Las colas de eco que cruzan el último compás continúan en el primero.
        first = round(start * RATE)
        left, right = gain * (1-pan), gain * (1+pan)
        for i, sample in enumerate(sound):
            index = 2 * ((first + i) % self.frames)
            self.data[index] += sample * left
            self.data[index+1] += sample * right

    def save(self, path):
        scale = 0.78 * 32767 / max(map(abs, self.data))
        pcm = array("h", (round(value * scale) for value in self.data))
        if sys.byteorder != "little":
            pcm.byteswap()
        with wave.open(str(path), "wb") as out:
            out.setparams((2, 2, RATE, 0, "NONE", "PCM"))
            out.writeframes(pcm.tobytes())


def theme():
    mix = Mix(len(SCORE) * BAR)
    kick, snare, hat = map(drum, ("kick", "snare", "hat"))
    for bar, (name, melody) in enumerate(SCORE):
        start = bar * BAR
        root, chord = CHORDS[name]
        for step, note, length in melody:
            when = start + step * BEAT / 4
            sound = tone("lead", note, length * BEAT / 4 * 0.93)
            mix.add(when, sound, 0.43, -0.05)
            mix.add(when + 0.375, sound, 0.09, 0.5)
            mix.add(when + 0.75, sound, 0.035, -0.55)
        for step, offset in [(0, 0), (3, 7), (4, 0), (6, 12)]:
            mix.add(start + step * 0.25, tone("bass", root + offset, 0.41 if step in (0, 4) else 0.2), 0.55)
        order = (0, 2, 1, 3, 2, 1, 3, 2) if bar < 8 else (3, 2, 0, 1, 2, 3, 1, 2)
        for step, index in enumerate(order):
            when = start + step * 0.25
            mix.add(when, tone("pluck", chord[index], 0.33), 0.15, (-1)**step * 0.38)
            if step % 2 or 8 <= bar < 15:
                mix.add(when, hat, 0.07 if step % 2 else 0.035, 0.24)
        for step in ([0, 3, 4] if bar % 4 == 2 else [0, 4]):
            mix.add(start + step * 0.25, kick, 0.52)
        for step in (2, 6):
            mix.add(start + step * 0.25, snare, 0.17, -0.15)
    return mix


def generate(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    theme().save(out / "background.wav")
    pickup = Mix(0.34)
    for i, note in enumerate((81, 86, 93)):
        pickup.add(i * 0.053, tone("bell", note, 0.23), 1 - 0.11*i, (i-1)*0.12)
    pickup.save(out / "collect.wav")
    defeat = Mix(0.93)
    for i, note in enumerate((69, 65, 61, 50)):
        length = 0.54 if i == 3 else 0.145
        defeat.add(0.13*i, tone("lead", note, length), 0.45)
        defeat.add(0.13*i, tone("bass", note-12, length), 0.62)
    defeat.save(out / "gameover.wav")


if __name__ == "__main__":
    generate()
