"""Makes every sound effect in this folder from maths, with no recordings.

Run from the repository root: python3 audio/generate_sounds.py (needs numpy).
The random seed is fixed, so a rerun gives the same files.
"""
import wave
from pathlib import Path

import numpy as np

# RATE: samples per second in every file.
RATE = 44100
# FOLDER: where the .wav files go, which is this script's own folder.
FOLDER = Path(__file__).parent
# rng: random source for all noise.
rng = np.random.default_rng(2077)


def clock(seconds):
    """Return the time of each sample. seconds: length of the sound."""
    return np.arange(int(RATE * seconds)) / RATE


def noise(seconds, low, high):
    """Return noise between two pitches that also loops without a click.

    seconds: length. low, high: lowest and highest frequency kept, in hertz.
    """
    # count: number of samples.
    count = int(RATE * seconds)
    # spectrum: random strength and phase for each frequency.
    spectrum = np.fft.rfft(rng.normal(size=count))
    # pitches: the frequency of each entry in spectrum.
    pitches = np.fft.rfftfreq(count, 1 / RATE)
    spectrum[(pitches < low) | (pitches > high)] = 0
    # result: the filtered noise, scaled to peak at 1.
    result = np.fft.irfft(spectrum, count)
    return result / np.abs(result).max()


def sweep(t, start, end, speed):
    """Return a tone that slides in pitch.

    t: sample times. start, end: first and final pitch in hertz.
    speed: how fast it slides; higher is quicker.
    """
    return np.sin(2 * np.pi * (end * t + (start - end) * (1 - np.exp(-speed * t)) / speed))


def save(name, sound, peak=0.9, loop=False):
    """Write one 16-bit mono file.

    name: file name without .wav. sound: the samples.
    peak: loudest sample, 0 to 1. loop: True to skip the fade at the end.
    """
    if not loop:
        # fade: last 5 ms brought down to silence, so the end does not click.
        fade = int(RATE * 0.005)
        sound = sound.copy()
        sound[-fade:] *= np.linspace(1, 0, fade)
    # data: the samples as 16-bit whole numbers.
    data = (sound / np.abs(sound).max() * peak * 32767).astype("<i2")
    # out: the open .wav file.
    with wave.open(str(FOLDER / f"{name}.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


# --- Loops. Every tone is a whole number of hertz, so one second repeats cleanly.

# t: sample times of the sound being built; reused by each block below.
t = clock(1.0)
# motor: four rotors slightly out of tune with each other, plus air noise.
motor = 0.25 * noise(1.0, 600, 5000)
# base: the pitch of one rotor. n: harmonic number, quieter as it rises.
for base in (176, 181, 187, 194):
    for n in range(1, 9):
        motor += np.sin(2 * np.pi * base * n * t + n * base) / n**1.2 * 0.3
save("motor", motor, 0.8, loop=True)

# static: radio hiss with a mains-like buzz, for jamming.
static = noise(1.0, 900, 9000) * (0.7 + 0.3 * np.sign(np.sin(2 * np.pi * 13 * t)))
static += 0.2 * np.sign(np.sin(2 * np.pi * 110 * t))
save("static", static, 0.7, loop=True)

# --- One-shots. np.exp(-x * t) makes a sound die away; a higher x is shorter.

t = clock(0.28)
save("gun", noise(0.28, 300, 9000) * np.exp(-28 * t)
     + 0.9 * sweep(t, 420, 60, 30) * np.exp(-16 * t)
     + 0.35 * sweep(t, 3200, 500, 45) * np.exp(-30 * t))

t = clock(0.12)
save("hit", sum(np.sin(2 * np.pi * pitch * t) for pitch in (1870, 2790, 4130)) * np.exp(-45 * t), 0.7)

t = clock(0.4)
save("hurt", noise(0.4, 100, 3000) * np.exp(-14 * t)
     + 0.6 * np.sign(sweep(t, 190, 55, 8)) * np.exp(-9 * t))

t = clock(2.0)
# boom: np.tanh squashes the peaks, which makes it sound louder and dirtier.
boom = 2.2 * noise(2.0, 30, 700) * np.exp(-2.6 * t) + 0.8 * noise(2.0, 700, 7000) * np.exp(-9 * t)
save("explosion", np.tanh(boom * 1.6 + 1.2 * sweep(t, 130, 32, 6) * np.exp(-3 * t)), 0.95)

t = clock(0.7)
# reload: a servo whine between two clacks.
reload = 0.18 * np.sign(sweep(t, 260, 620, 4)) * np.sin(np.pi * t / 0.7) ** 2
# start: when each clack happens, in seconds.
for start in (0.0, 0.55):
    # since: time since this clack; its sound is zero before it starts.
    since = np.maximum(t - start, 0)
    reload += noise(0.7, 800, 6000) * np.exp(-60 * since) * (t >= start)
save("reload", reload, 0.6)

t = clock(0.08)
save("click", sweep(t, 1500, 900, 40) * np.exp(-50 * t), 0.6)

t = clock(0.8)
# slow: a deep falling tone with a hollow second voice, for bullet time starting.
slow = (sweep(t, 700, 45, 6) + 0.5 * sweep(t, 1060, 68, 6)) * np.exp(-3 * t)
save("slow_in", slow, 0.8)
# Ending bullet time is the same sound backwards, so it rises.
save("slow_out", slow[::-1], 0.6)

t = clock(1.3)
# missile: a hard kick, then a rocket's roar moving away.
missile = 1.4 * noise(1.3, 60, 900) * np.exp(-3.5 * t) + 0.7 * noise(1.3, 900, 8000) * np.exp(-5 * t)
save("missile", np.tanh(1.6 * missile + sweep(t, 240, 50, 12) * np.exp(-9 * t)), 0.85)

t = clock(0.45)
# bomb: the latch letting go, then a short falling whistle.
save("bomb", noise(0.45, 500, 5000) * np.exp(-70 * t) + 0.35 * sweep(t, 1500, 700, 2) * np.sin(np.pi * t / 0.45), 0.6)

t = clock(0.14)
# lock: two quick rising beeps. np.where picks the first pitch for the first half.
save("lock", np.sin(2 * np.pi * np.where(t < 0.07, 1250, 1870) * t) * (np.abs(t - 0.07) > 0.008), 0.5)

# --- Gunship ----------------------------------------------------------------

t = clock(1.0)
# engines: four propellers far too close to your head. The slow beat comes from their
# pitches being one or two hertz apart.
engines = 1.3 * noise(1.0, 40, 400) + 0.25 * noise(1.0, 400, 2500)
# base: blades passing per second. n: harmonic number.
for base in (68, 69, 71, 72):
    for n in range(1, 7):
        engines += np.sin(2 * np.pi * base * n * t + n * base) / n * 0.5
save("engines", np.tanh(engines * 0.7), 0.8, loop=True)

t = clock(0.3)
# cannon_25: one shot of a very fast gun; many overlap into a tearing buzz.
save("cannon_25", np.tanh(1.8 * noise(0.3, 80, 2500) * np.exp(-22 * t)
     + 1.5 * sweep(t, 260, 55, 30) * np.exp(-15 * t)), 0.8)

t = clock(0.9)
# cannon_40: a hard thump, then the case hitting the floor.
# since: time since the case lands; its sound is zero before.
since = np.maximum(t - 0.38, 0)
case = sum(np.sin(2 * np.pi * pitch * t) for pitch in (1130, 1720, 2650)) * np.exp(-18 * since) * (t > 0.38)
save("cannon_40", np.tanh(2.4 * noise(0.9, 40, 1500) * np.exp(-13 * t)
     + 2.4 * sweep(t, 190, 38, 18) * np.exp(-8 * t)) + 0.05 * case, 0.92)

t = clock(2.2)
# cannon_105: the whole aircraft jumps. A crack, a very deep push and a long metal shudder.
save("cannon_105", np.tanh(3.0 * noise(2.2, 25, 900) * np.exp(-5 * t)
     + 1.2 * noise(2.2, 900, 6000) * np.exp(-28 * t)
     + 3.2 * sweep(t, 150, 26, 9) * np.exp(-3.2 * t)
     + 0.3 * np.sin(2 * np.pi * 83 * t) * np.sin(2 * np.pi * 11 * t) * np.exp(-2.2 * t)), 0.97)

t = clock(2.6)
# rumble: an explosion heard from far above, almost only bass, swelling for a moment first.
save("rumble", np.tanh(2.6 * noise(2.6, 22, 260) * np.exp(-2 * t) * np.minimum(t / 0.03, 1)
     + 1.8 * sweep(t, 75, 24, 4) * np.exp(-2.4 * t)), 0.95)

t = clock(0.6)
# breech: a big shell going in and the block slamming shut behind it.
since = np.maximum(t - 0.3, 0)
save("breech", noise(0.6, 300, 2500) * np.exp(-30 * t) * 0.5
     + (noise(0.6, 120, 1800) + np.sin(2 * np.pi * 210 * t)) * np.exp(-24 * since) * (t >= 0.3), 0.7)
