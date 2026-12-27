"""Decode DB.dat, StringTable.dat and options.dat of GitS: SAC - First Assault Online.

    python docs/tools/decode_tables.py "<game>/Data" <output folder>

Every file in these archives is XORed with the same keystream, always from its
first byte. The generator is not known, so the keystream is worked out from the
files themselves; docs/game-data.md describes the method. Needs numpy and takes
about a minute. Tables are written as UTF-8 TSV, text files as UTF-8.
"""
import os
import struct
import sys

import numpy as np

sys.dont_write_bytecode = True  # keep the add-on's source folder clean
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "firstassault_importer"))
from core.archive import Archive  # noqa: E402

LATIN = ("eng", "esp", "fra", "ger", "ita", "por", "pol", "tur")
# Every string table starts with these three lines.
KNOWN = "\ufeffint\tchar_256\r\nserial_id\tvalue\r\nfieldDesc\t문자열 내용.\r\n".encode("utf-16-le")
SAMPLE = "The enemy team has captured the area. Weapon 1023400\t[Section 9] Mission 5011002\r\n" * 4
XOR = (np.arange(256)[:, None] ^ np.arange(256)[None, :]).astype(np.uint8)
DESC = 108  # size of one column descriptor


class Table:
    def __init__(self, data, key):
        self.data = data
        self.cols, self.rows, self.size = struct.unpack_from("<3I", (data[:20] ^ key[:20]).tobytes(), 8)
        self.body = 20 + DESC * self.cols
        if len(data) != self.body + self.rows * self.size:
            raise ValueError("not a table of the known layout")


def histogram(plain, period):
    """Count each byte value in each column of records that are `period` bytes long."""
    cell = (np.arange(len(plain)) % period) * 256 + plain
    return np.bincount(cell, minlength=period * 256).reshape(period, 256).astype(np.float32)


def column_score(hist, column, enc, current):
    """Log likelihood of all 256 key values, from what the column holds in other records."""
    i = np.arange(len(enc))
    h = hist[column].copy()
    h[i, enc ^ current] -= 1  # leave the byte itself out
    h = np.maximum(h, 0)
    p = np.log((h + 2 / 256) / (h.sum(1, keepdims=True) + 2))
    return p[i[:, None], XOR[enc]]


def text_prior(plain):
    """Log likelihood of low bytes (even offsets) and high bytes (odd offsets) of the text."""
    h = histogram(plain, 2) + 0.02
    return np.log(h / h.sum(1, keepdims=True))


def text_score(texts, prior, a, b):
    """Evidence of the string tables for the key bytes a..b."""
    s = np.zeros((b - a, 256), np.float32)
    for group in texts:  # one file in all Latin languages: equal bytes there are not independent
        seen = np.zeros((b - a, 256), bool)
        for t in group:
            v = t[a:b]
            i = np.arange(len(v))
            weight = np.where(seen[i, v], 0.1, 1.0).astype(np.float32)
            seen[i, v] = True
            for parity in (0, 1):
                m = i[(parity - a) % 2::2]
                s[m] += prior[parity][XOR[v[m]]] * weight[m, None]
    return s


def table_score(tables, key, pos, limit):
    """Evidence of the tables for the key bytes at `pos`, using what lies below `limit`."""
    s = np.zeros((len(pos), 256), np.float32)
    heads = sum(histogram(t.data[20:t.body] ^ key[20:t.body], DESC) for t in tables)
    for t in tables:
        m = np.nonzero(pos < min(t.body, limit))[0]
        if len(m):
            p = pos[m]
            s[m] += column_score(heads, (p - 20) % DESC, t.data[p], key[p])
        end = min(len(t.data), limit)
        m = np.nonzero((pos >= t.body) & (pos < end))[0]
        if t.rows > 1 and len(m):
            p = pos[m]
            hist = histogram(t.data[t.body:end] ^ key[t.body:end], t.size)
            s[m] += column_score(hist, (p - t.body) % t.size, t.data[p], key[p])
    return s


def extend(tables, texts, prior, key, start, end, block=512):
    """Go on past the text, block by block, from what each column held so far."""
    margin = np.zeros(len(key), np.float32)
    live = [t for t in tables if len(t.data) > start]
    for t in live:
        plain = t.data[t.body:start] ^ key[t.body:start]
        t.all = histogram(plain, t.size) + 0.02
        t.recent = np.zeros((t.size, 256), np.float32)  # the last few records count for more
        n = len(plain)
        for q in range(min(6, n // t.size), 0, -1):
            at = np.arange(n - q * t.size, n - (q - 1) * t.size)
            t.recent *= 0.6
            t.recent[at % t.size, plain[at]] += 1
    for a in range(start, end, block):
        b = min(a + block, end)
        s = text_score(texts, prior, a, b)
        now = [t for t in live if len(t.data) >= b]
        for t in now:
            t.col = (np.arange(a, b) - t.body) % t.size
            h, r = t.all[t.col], t.recent[t.col]
            p = 0.5 * h / h.sum(1, keepdims=True) + 0.45 * r / np.maximum(r.sum(1, keepdims=True), 1e-6) + 0.05 / 256
            s += np.log(p)[np.arange(b - a)[:, None], XOR[t.data[a:b]]]
        key[a:b] = s.argmax(1)
        top = np.partition(s, -2, axis=1)
        margin[a:b] = top[:, -1] - top[:, -2]
        for t in now:
            plain = t.data[a:b] ^ key[a:b]
            np.add.at(t.all, (t.col, plain), 1)
            t.recent[np.unique(t.col)] *= 0.6
            np.add.at(t.recent, (t.col, plain), 1)
    return margin


def review(tables, key, pos, end):
    """Score single key bytes from the whole column and from the records just before and after."""
    s = np.zeros((len(pos), 256), np.float32)
    for t in tables:
        last = min(len(t.data), end)
        m = np.nonzero((pos >= t.body) & (pos < last))[0]
        if not len(m):
            continue
        p, i = pos[m], np.arange(len(m))
        plain = t.data[t.body:last] ^ key[t.body:last]
        h = histogram(plain, t.size)[(p - t.body) % t.size]
        h[i, plain[p - t.body]] -= 1
        h += 0.02
        near = np.full((len(m), 256), 1e-6, np.float32)
        for step in range(1, 7):
            for q in (p - step * t.size, p + step * t.size):
                ok = (q >= t.body) & (q < last)
                near[i[ok], plain[q[ok] - t.body]] += 0.6 ** step
        share = 0.5 * h / h.sum(1, keepdims=True) + 0.45 * near / near.sum(1, keepdims=True) + 0.05 / 256
        s[m] += np.log(share)[i[:, None], XOR[t.data[p]]]
    return s


def recover(texts, raw_tables):
    """Return the keystream, as far as at least two files cover it."""
    end = sorted(map(len, raw_tables))[-2]
    key = np.zeros(max(map(len, raw_tables)), np.uint8)
    start = len(KNOWN)
    first = np.array([t[:start] for g in texts for t in g]) ^ np.frombuffer(KNOWN, np.uint8)
    if (first != first[0]).any():
        raise ValueError("the string tables do not start as expected")
    key[:start] = first[0]
    tables = [Table(t, key) for t in raw_tables]

    # 1. Text alone, as far as 20 files reach.
    dense = sorted(len(t) for g in texts for t in g)[-20] // 2 * 2
    prior = text_prior(np.frombuffer(SAMPLE.encode("utf-16-le"), np.uint8))
    for _ in range(2):
        s = text_score(texts, prior, start, dense)
        key[start:dense] = s.argmax(1)
        plain = [t[:dense] ^ key[:min(len(t), dense)] for g in texts for t in g]
        prior = text_prior(np.concatenate(plain))

    # 2. Text and tables together.
    pos = np.arange(start, dense)
    for part in np.array_split(np.arange(len(pos)), 8):
        s[part] += table_score(tables, key, pos[part], dense)
    key[start:dense] = s.argmax(1)

    # 3. The rest from the tables, then the doubtful bytes again with all records known.
    margin = extend(tables, texts, prior, key, dense, end)
    longest = max(len(t) for g in texts for t in g)
    weak = np.nonzero(margin[longest:end] < 10)[0] + longest
    for _ in range(2):
        key[weak] = review(tables, key, weak, end).argmax(1)
    return key[:end]


def read_table(plain):
    """Return (columns, rows); a column is (name, type, count, size, offset)."""
    cols, rows, size = struct.unpack_from("<3I", plain, 8)
    columns = []
    for i in range(cols):
        o = 20 + DESC * i
        kind, count, width, offset = struct.unpack_from("<4I", plain, o)
        name = plain[o + 46:o + 106].decode("utf-16-le", "replace").split("\0")[0]
        columns.append((name, kind, count, width, offset))
    body, out = 20 + DESC * cols, []
    for j in range(rows):
        rec = plain[body + j * size:body + (j + 1) * size]
        if len(rec) < size:
            break  # past the recovered keystream
        row = []
        for _, kind, count, width, offset in columns:
            cell = []
            for k in range(count):
                v = rec[offset + k * width:offset + (k + 1) * width]
                if kind == 0:
                    cell.append(v.decode("utf-16-le", "replace").split("\0")[0])
                elif kind == 5:
                    cell.append(f"{struct.unpack('<f', v)[0]:.6g}")
                else:
                    cell.append(str(int.from_bytes(v, "little", signed=width == 4)))
            row.append("|".join(cell))
        out.append(row)
    return columns, out


def main(data_dir, out_dir):
    files = {}
    for stem in ("DB", "StringTable", "options"):
        archive = Archive(os.path.join(data_dir, stem + ".dat"))
        for name in archive.entries:
            if name.endswith((".tdb", ".txt", ".ini")):
                files[name] = np.frombuffer(archive.read(name), np.uint8)
    groups = {}
    for name, d in files.items():
        parts = name.split("/")
        if parts[0] == "stringtable" and parts[1] in LATIN:
            groups.setdefault(parts[-1].rsplit("_", 1)[0], []).append(d)
    key = recover(list(groups.values()), [d for n, d in files.items() if n.endswith(".tdb")])

    linked = columns_total = 0
    for name, d in files.items():
        n = min(len(d), len(key))
        plain = (d[:n] ^ key[:n]).tobytes()
        path = os.path.join(out_dir, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if name.endswith(".tdb"):
            columns, rows = read_table(plain)
            size = struct.unpack_from("<I", plain, 16)[0]
            ends = [c[4] for c in columns[1:]] + [size]
            linked += sum(c[4] + c[2] * c[3] == e for c, e in zip(columns, ends))
            columns_total += len(columns)
            lines = ["\t".join(c[0] for c in columns)]
            lines += ["\t".join(v.replace("\t", " ").replace("\r", "").replace("\n", "\\n") for v in r) for r in rows]
            text = "\n".join(lines) + "\n"
            path = path[:-4] + ".tsv"
        elif name.endswith(".txt"):
            text = plain.decode("utf-16", "replace").replace("\r\n", "\n")
        else:
            text = plain.decode("cp949", "replace").replace("\r\n", "\n")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(f"{len(files)} files written, {len(key)} key bytes recovered")
    print(f"check: {linked} of {columns_total} column offsets agree with the column before them")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
