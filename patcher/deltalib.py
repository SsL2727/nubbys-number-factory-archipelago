"""Tiny copy/insert binary delta format (stdlib only).

Patch file layout:  b"NNFD1" + zlib( ops )
ops:  0x00 <u64 old_offset> <u64 length>   copy bytes from the original file
      0x01 <u64 length> <bytes>            insert literal bytes
Applying needs only the original file; the result is hash-verified by the caller.
"""
import hashlib
import struct
import zlib

MAGIC = b"NNFD1"
BLOCK = 32
CHUNK = 1 << 20


def sha256_file(path, progress=None):
    h = hashlib.sha256()
    total = 0
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            total += len(b)
            if progress:
                progress(total)
    return h.hexdigest()


def apply_delta(old_path, delta_path, out_path, progress=None):
    """Write the patched file to out_path; returns its sha256 hex digest."""
    with open(delta_path, "rb") as f:
        raw = f.read()
    if raw[:5] != MAGIC:
        raise ValueError("Not a valid NNF patch file.")
    ops = zlib.decompress(raw[5:])
    h = hashlib.sha256()
    pos = 0
    done = 0
    with open(old_path, "rb") as old, open(out_path, "wb") as out:
        while pos < len(ops):
            kind = ops[pos]
            if kind == 0:
                off, ln = struct.unpack_from("<QQ", ops, pos + 1)
                pos += 17
                old.seek(off)
                left = ln
                while left:
                    b = old.read(min(left, CHUNK))
                    if not b:
                        raise ValueError("Original file is shorter than the patch expects.")
                    out.write(b)
                    h.update(b)
                    left -= len(b)
            elif kind == 1:
                (ln,) = struct.unpack_from("<Q", ops, pos + 1)
                pos += 9
                b = ops[pos:pos + ln]
                pos += ln
                out.write(b)
                h.update(b)
            else:
                raise ValueError("Corrupt patch file.")
            done += 1
            if progress and done % 2000 == 0:
                progress(pos / len(ops))
    return h.hexdigest()


def make_delta(old, new):
    """old/new: bytes. Returns patch file bytes."""
    index = {}
    for p in range(0, len(old) - BLOCK + 1, BLOCK):
        index.setdefault(old[p:p + BLOCK], p)

    ops = bytearray()
    lit_start = 0  # start of pending literal in new

    def match_len(i, p):
        # length of common run old[p:]/new[i:]
        n = 0
        step = 4096
        lim = min(len(old) - p, len(new) - i)
        while n < lim:
            s = min(step, lim - n)
            if old[p + n:p + n + s] == new[i + n:i + n + s]:
                n += s
            else:
                a, b = old[p + n:p + n + s], new[i + n:i + n + s]
                k = 0
                while a[k] == b[k]:
                    k += 1
                return n + k
        return n

    def flush_literal(end):
        nonlocal lit_start
        if end > lit_start:
            ops.extend(b"\x01" + struct.pack("<Q", end - lit_start))
            ops.extend(new[lit_start:end])
        lit_start = end

    def emit_copy(p, ln):
        ops.extend(b"\x00" + struct.pack("<QQ", p, ln))

    i = 0
    predicted = 0
    n_new = len(new)
    while i < n_new:
        ml = match_len(i, predicted) if predicted < len(old) else 0
        if ml >= 16:
            flush_literal(i)
            emit_copy(predicted, ml)
            i += ml
            lit_start = i
            predicted += ml
            continue
        # resync: find next aligned old block inside new
        j = i + 1
        found = None
        while j <= n_new - BLOCK:
            p = index.get(new[j:j + BLOCK])
            if p is not None:
                found = (j, p)
                break
            j += 1
        if not found:
            break
        j, p = found
        # extend backwards (not past the pending literal start)
        while j > lit_start and p > 0 and new[j - 1] == old[p - 1]:
            j -= 1
            p -= 1
        ml = match_len(j, p)
        flush_literal(j)
        emit_copy(p, ml)
        i = j + ml
        lit_start = i
        predicted = p + ml
    flush_literal(n_new)
    return MAGIC + zlib.compress(bytes(ops), 9)
