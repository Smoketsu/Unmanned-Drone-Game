"""Makes the gunship crew's voice lines in audio/radio.

The voice is Kokoro (Apache 2.0 licence), run on this computer. To run it again:
    pip install kokoro-onnx soundfile numpy
    download kokoro-v1.0.onnx and voices-v1.0.bin from
    https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0
    python3 audio/generate_radio.py <folder with those two files>
It also needs ffmpeg. The game itself only uses the finished .ogg files.
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile
from kokoro_onnx import Kokoro

# LINES: file name to spoken words. radio.gd holds the same names for the subtitles.
LINES = {
    "on_station": "Gunship on station. Cleared to engage.",
    "drone": "Copy. Drone is yours.",
    "kill_1": "Good kill.",
    "kill_2": "Target down.",
    "kill_3": "Good hit. Good hit.",
    "kill_4": "That's a hit. Keep it coming.",
    "many_1": "Multiple targets down. Nice shooting.",
    "many_2": "Good effect on target.",
    "loaded": "One oh five is up.",
    "missile": "Missile launch! Take out that launcher.",
    "hurt": "We're taking hits up here.",
}
# VOICE: Kokoro's name for the speaker. SPEED: 1 is normal talking speed.
VOICE = "am_michael"
SPEED = 1.15
# FOLDER: where the finished lines go.
FOLDER = Path(__file__).parent / "radio"


def radio(voice, rate, rng):
    """Return a voice as it sounds over a poor radio.

    voice: samples from -1 to 1. rate: samples per second. rng: random source.
    """
    # pad: silence with hiss before and after the words, as the key is pressed and let go.
    pad = int(rate * 0.12)
    voice = np.pad(voice / np.abs(voice).max(), pad)
    # spectrum, pitches: the voice as frequencies, to keep only what a radio carries.
    spectrum = np.fft.rfft(voice)
    pitches = np.fft.rfftfreq(len(voice), 1 / rate)
    spectrum[(pitches < 420) | (pitches > 3000)] = 0
    voice = np.fft.irfft(spectrum, len(voice))
    # np.tanh squashes the peaks, like an overdriven microphone.
    voice = np.tanh(voice / np.abs(voice).max() * 4) * 0.8
    voice += rng.normal(size=len(voice)) * 0.035
    # t: time of each sample. click: the key's click at both ends.
    t = np.arange(pad) / rate
    click = np.sin(2 * np.pi * 1400 * t) * np.exp(-90 * t) * 0.35
    voice[:pad] += click
    voice[-pad:] += click
    return voice / np.abs(voice).max() * 0.85


if __name__ == "__main__":
    # models: folder with the two downloaded files.
    models = Path(sys.argv[1])
    speaker = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    rng = np.random.default_rng(130)
    FOLDER.mkdir(exist_ok=True)
    # name, words: one line of LINES.
    for name, words in LINES.items():
        samples, rate = speaker.create(words, voice=VOICE, speed=SPEED, lang="en-us")
        # wav: a temporary uncompressed file for ffmpeg.
        wav = FOLDER / f"{name}.wav"
        soundfile.write(wav, radio(samples, rate, rng), rate)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-c:a", "libvorbis",
                        "-q:a", "3", FOLDER / f"{name}.ogg"], check=True)
        wav.unlink()
