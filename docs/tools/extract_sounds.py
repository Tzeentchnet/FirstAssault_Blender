"""List or extract the sounds of a GitS: SAC - First Assault Online FMOD bank.

    python docs/tools/extract_sounds.py <bank>.fsb                    list all sounds
    python docs/tools/extract_sounds.py <bank>.fsb <folder> [text]    extract those whose name has text in it

IMA ADPCM sounds are written as .wav, MPEG sounds as .mp3. docs/audio.md
describes the format. Needs numpy.
"""
import os
import struct
import sys
import wave

import numpy as np

KEY = b"%lAn2{Pi*Lhw3T}@7*!kV=?qS$@iNlJ"
RATES = {1: 8000, 2: 11000, 3: 11025, 4: 16000, 5: 22050, 6: 24000, 7: 32000, 8: 44100, 9: 48000}
REVERSED = np.array([int(f"{i:08b}"[::-1], 2) for i in range(256)], np.uint8)
STEPS = np.array([
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107,
    118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894,
    6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794,
    32767])
INDEX = np.array([-1, -1, -1, -1, 2, 4, 6, 8])


def decrypt(data):
    """Reverse the bits of every byte, then XOR with the repeating key."""
    raw = REVERSED[np.frombuffer(data, np.uint8)]
    return (raw ^ np.resize(np.frombuffer(KEY, np.uint8), len(raw))).tobytes()


def read_bank(d):
    """Return (mode, sounds); a sound is (name, rate, channels, samples, start, end)."""
    magic, version, count, headers, names, size, mode = struct.unpack_from("<4s6I", d, 0)
    if magic != b"FSB5" or version != 1:
        raise ValueError("not an FSB5 bank")
    base, o, found = 60 + headers + names, 60, []
    for _ in range(count):
        v = struct.unpack_from("<Q", d, o)[0]
        o += 8
        more, rate, channels = v & 1, RATES.get(v >> 1 & 15, 44100), (v >> 5 & 1) + 1
        start, samples = (v >> 6 & 0xFFFFFFF) * 16, v >> 34
        while more:
            c = struct.unpack_from("<I", d, o)[0]
            more, length, kind = c & 1, c >> 1 & 0xFFFFFF, c >> 25
            if kind == 1:
                channels = d[o + 4]
            elif kind == 2:
                rate = struct.unpack_from("<I", d, o + 4)[0]
            o += 4 + length
        found.append((rate, channels, samples, base + start))
    ends = [f[3] for f in found[1:]] + [base + size]
    table = 60 + headers
    sounds = []
    for i, (f, end) in enumerate(zip(found, ends)):
        p = table + struct.unpack_from("<I", d, table + 4 * i)[0]
        sounds.append((d[p:d.index(b"\0", p)].decode("latin1"), *f, end))
    return mode, sounds


def decode_ima(data, channels, samples):
    """A block has, per channel, s16 sample, u8 step index, u8 0 and 63 nibbles (a 64th is always 0).

    That makes 64 samples: the one in the header, then one per nibble. The channels
    of a stereo sound take turns every four bytes.
    """
    blocks = len(data) // (36 * channels)
    b = np.frombuffer(data, np.uint8, blocks * 36 * channels).reshape(blocks, 9, channels, 4)
    b = b.transpose(0, 2, 1, 3).reshape(blocks * channels, 36)  # one row per block and channel
    value = b[:, :2].copy().view("<i2")[:, 0].astype(np.int32)
    index = np.minimum(b[:, 2].astype(np.int32), 88)
    nibbles = np.stack([b[:, 4:] & 15, b[:, 4:] >> 4], 2).reshape(len(b), 64).astype(np.int32)
    out = np.empty((len(b), 64), np.int16)
    for i in range(64):
        out[:, i] = value
        n, step = nibbles[:, i], STEPS[index]
        delta = (step >> 3) + (step >> 2) * (n & 1) + (step >> 1) * (n >> 1 & 1) + step * (n >> 2 & 1)
        value = np.clip(value + np.where(n & 8, -delta, delta), -32768, 32767)
        index = np.clip(index + INDEX[n & 7], 0, 88)
    return out.reshape(blocks, channels, 64).transpose(0, 2, 1).reshape(-1, channels)[:samples]


def main(path, folder=None, text=""):
    with open(path, "rb") as f:
        d = decrypt(f.read())
    mode, sounds = read_bank(d)
    if mode not in (7, 11):
        sys.exit(f"unexpected codec {mode}")
    for name, rate, channels, samples, start, end in sounds:
        if text.lower() not in name.lower():
            continue
        print(f"{name}\t{rate} Hz\t{channels} ch\t{samples / rate:.2f} s")
        if folder is None:
            continue
        os.makedirs(folder, exist_ok=True)
        target = os.path.join(folder, os.path.basename(name))
        if mode == 11:
            with open(target + ".mp3", "wb") as f:
                f.write(d[start:end])
        else:
            pcm = decode_ima(d[start:end], channels, samples)
            with wave.open(target + ".wav", "wb") as w:
                w.setparams((channels, 2, rate, 0, "NONE", ""))
                w.writeframes(pcm.astype("<i2").tobytes())


if __name__ == "__main__":
    if not 2 <= len(sys.argv) <= 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
