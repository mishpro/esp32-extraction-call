"""QR Code encoder (byte mode) for the 128x64 OLED.

Trimmed port of Project Nayuki's QR Code generator (MIT License,
https://www.nayuki.io/page/qr-code-generator-library). Only byte mode and
versions 1..10 are kept, type annotations and CPython-only imports are gone,
so the module runs on MicroPython 1.29 (about 3 KB of bytecode).

``encode()`` returns a ``QRCode``; ``matrix`` is a list of bytearrays of 0/1
(1 = dark), top row first. The setup screen encodes a ``WIFI:`` payload of
about 38 bytes, which lands in version 3 at ECC M: 29x29 modules.
"""

MIN_VERSION = 1
MAX_VERSION = 10

LEVELS = ("L", "M", "Q", "H")

_PENALTY_N1 = 3
_PENALTY_N2 = 3
_PENALTY_N3 = 40
_PENALTY_N4 = 10

# Indexed by [ecc level][version]; index 0 of the version axis is unused.
_ECC_CODEWORDS_PER_BLOCK = (
    (-1, 7, 10, 15, 20, 26, 18, 20, 24, 30, 18),  # L
    (-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26),  # M
    (-1, 13, 22, 18, 26, 18, 24, 18, 22, 20, 24),  # Q
    (-1, 17, 28, 22, 16, 22, 28, 26, 26, 24, 28),  # H
)
_NUM_BLOCKS = (
    (-1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 4),  # L
    (-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5),  # M
    (-1, 1, 1, 2, 2, 4, 4, 6, 6, 8, 8),  # Q
    (-1, 1, 1, 2, 4, 4, 4, 5, 6, 8, 8),  # H
)
_FORMAT_BITS = (1, 0, 3, 2)  # L, M, Q, H

_MASKS = (
    lambda x, y: (x + y) % 2,
    lambda x, y: y % 2,
    lambda x, y: x % 3,
    lambda x, y: (x + y) % 3,
    lambda x, y: (x // 3 + y // 2) % 2,
    lambda x, y: x * y % 2 + x * y % 3,
    lambda x, y: (x * y % 2 + x * y % 3) % 2,
    lambda x, y: ((x + y) % 2 + x * y % 3) % 2,
)


class DataTooLong(ValueError):
    """The payload does not fit into the requested versions."""


def _level_index(ecl):
    try:
        return LEVELS.index(ecl)
    except ValueError:
        raise ValueError("ecl must be one of L, M, Q, H")


def _num_raw_data_modules(ver):
    result = (16 * ver + 128) * ver + 64
    if ver >= 2:
        numalign = ver // 7 + 2
        result -= (25 * numalign - 10) * numalign - 55
        if ver >= 7:
            result -= 36
    return result


def _num_data_codewords(ver, level):
    return (
        _num_raw_data_modules(ver) // 8
        - _ECC_CODEWORDS_PER_BLOCK[level][ver] * _NUM_BLOCKS[level][ver]
    )


def _rs_multiply(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_divisor(degree):
    result = bytearray(degree - 1)
    result.append(1)
    root = 1
    for _ in range(degree):
        for j in range(degree):
            result[j] = _rs_multiply(result[j], root)
            if j + 1 < degree:
                result[j] ^= result[j + 1]
        root = _rs_multiply(root, 0x02)
    return result


def _rs_remainder(data, divisor):
    result = bytearray(len(divisor))
    for b in data:
        factor = b ^ result[0]
        # Shift left by one byte without del bytearray[:1] (not supported).
        for i in range(len(result) - 1):
            result[i] = result[i + 1]
        result[len(result) - 1] = 0
        for i in range(len(divisor)):
            result[i] ^= _rs_multiply(divisor[i], factor)
    return result


def _add_ecc_and_interleave(data, ver, level):
    numblocks = _NUM_BLOCKS[level][ver]
    blockecclen = _ECC_CODEWORDS_PER_BLOCK[level][ver]
    rawcodewords = _num_raw_data_modules(ver) // 8
    numshortblocks = numblocks - rawcodewords % numblocks
    shortblocklen = rawcodewords // numblocks

    divisor = _rs_divisor(blockecclen)
    blocks = []
    k = 0
    for i in range(numblocks):
        end = k + shortblocklen - blockecclen + (0 if i < numshortblocks else 1)
        dat = bytearray(data[k:end])
        k = end
        ecc = _rs_remainder(dat, divisor)
        if i < numshortblocks:
            dat.append(0)
        blocks.append(dat + ecc)

    result = bytearray()
    for i in range(len(blocks[0])):
        for j in range(numblocks):
            if (i != shortblocklen - blockecclen) or (j >= numshortblocks):
                result.append(blocks[j][i])
    return result


def _get_bit(value, index):
    return (value >> index) & 1 != 0


class QRCode:
    """A finished symbol: ``matrix[y][x]`` is 1 for a dark module."""

    def __init__(self, version, ecl, data_codewords, mask):
        self.version = version
        self.size = version * 4 + 17
        self.level = ecl
        self.mask = mask
        self.matrix = [bytearray(self.size) for _ in range(self.size)]
        self._function = [bytearray(self.size) for _ in range(self.size)]

        self._draw_function_patterns()
        self._draw_codewords(_add_ecc_and_interleave(data_codewords, version, _level_index(ecl)))

        if mask < 0:
            best = 0
            best_score = 1 << 30
            for i in range(8):
                self._apply_mask(i)
                self._draw_format_bits(i)
                score = self._penalty()
                if score < best_score:
                    best = i
                    best_score = score
                self._apply_mask(i)
            mask = best
        self.mask = mask
        self._apply_mask(mask)
        self._draw_format_bits(mask)
        self._function = None

    def _set_function(self, x, y, dark):
        self.matrix[y][x] = 1 if dark else 0
        self._function[y][x] = 1

    def _draw_function_patterns(self):
        size = self.size
        for i in range(size):
            self._set_function(6, i, i % 2 == 0)
            self._set_function(i, 6, i % 2 == 0)
        self._draw_finder(3, 3)
        self._draw_finder(size - 4, 3)
        self._draw_finder(3, size - 4)
        positions = self._alignment_positions()
        last = len(positions) - 1
        for i in range(len(positions)):
            for j in range(len(positions)):
                if not ((i == 0 and j == 0) or (i == 0 and j == last) or (i == last and j == 0)):
                    self._draw_alignment(positions[i], positions[j])
        self._draw_format_bits(0)
        self._draw_version()

    def _draw_format_bits(self, mask):
        data = _FORMAT_BITS[_level_index(self.level)] << 3 | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = (data << 10 | rem) ^ 0x5412

        for i in range(6):
            self._set_function(8, i, _get_bit(bits, i))
        self._set_function(8, 7, _get_bit(bits, 6))
        self._set_function(8, 8, _get_bit(bits, 7))
        self._set_function(7, 8, _get_bit(bits, 8))
        for i in range(9, 15):
            self._set_function(14 - i, 8, _get_bit(bits, i))

        for i in range(8):
            self._set_function(self.size - 1 - i, 8, _get_bit(bits, i))
        for i in range(8, 15):
            self._set_function(8, self.size - 15 + i, _get_bit(bits, i))
        self._set_function(8, self.size - 8, True)

    def _draw_version(self):
        if self.version < 7:
            return
        rem = self.version
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = self.version << 12 | rem
        for i in range(18):
            bit = _get_bit(bits, i)
            a = self.size - 11 + i % 3
            b = i // 3
            self._set_function(a, b, bit)
            self._set_function(b, a, bit)

    def _draw_finder(self, x, y):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                xx = x + dx
                yy = y + dy
                if 0 <= xx < self.size and 0 <= yy < self.size:
                    ring = max(abs(dx), abs(dy))
                    self._set_function(xx, yy, ring != 2 and ring != 4)

    def _draw_alignment(self, x, y):
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                self._set_function(x + dx, y + dy, max(abs(dx), abs(dy)) != 1)

    def _alignment_positions(self):
        if self.version == 1:
            return []
        numalign = self.version // 7 + 2
        step = (self.version * 8 + numalign * 3 + 5) // (numalign * 4 - 4) * 2
        result = [self.size - 7 - i * step for i in range(numalign - 1)] + [6]
        result.reverse()
        return result

    def _draw_codewords(self, data):
        i = 0
        total = len(data) * 8
        for right in range(self.size - 1, 0, -2):
            if right <= 6:
                right -= 1
            upward = (right + 1) & 2 == 0
            for vert in range(self.size):
                y = self.size - 1 - vert if upward else vert
                for j in range(2):
                    x = right - j
                    if not self._function[y][x] and i < total:
                        self.matrix[y][x] = 1 if _get_bit(data[i >> 3], 7 - (i & 7)) else 0
                        i += 1

    def _apply_mask(self, mask):
        fn = _MASKS[mask]
        for y in range(self.size):
            row = self.matrix[y]
            marked = self._function[y]
            for x in range(self.size):
                if not marked[x] and fn(x, y) == 0:
                    row[x] ^= 1

    def _penalty(self):
        result = 0
        size = self.size
        matrix = self.matrix
        for y in range(size):
            runcolor = 0
            run = 0
            hist = [0] * 7
            for x in range(size):
                if matrix[y][x] == runcolor:
                    run += 1
                    if run == 5:
                        result += _PENALTY_N1
                    elif run > 5:
                        result += 1
                else:
                    self._add_history(hist, run)
                    if runcolor == 0:
                        result += self._count_patterns(hist) * _PENALTY_N3
                    runcolor = matrix[y][x]
                    run = 1
            result += self._terminate_and_count(hist, runcolor, run) * _PENALTY_N3
        for x in range(size):
            runcolor = 0
            run = 0
            hist = [0] * 7
            for y in range(size):
                if matrix[y][x] == runcolor:
                    run += 1
                    if run == 5:
                        result += _PENALTY_N1
                    elif run > 5:
                        result += 1
                else:
                    self._add_history(hist, run)
                    if runcolor == 0:
                        result += self._count_patterns(hist) * _PENALTY_N3
                    runcolor = matrix[y][x]
                    run = 1
            result += self._terminate_and_count(hist, runcolor, run) * _PENALTY_N3

        for y in range(size - 1):
            row = matrix[y]
            below = matrix[y + 1]
            for x in range(size - 1):
                if row[x] == row[x + 1] == below[x] == below[x + 1]:
                    result += _PENALTY_N2

        dark = 0
        for row in matrix:
            for cell in row:
                dark += cell
        total = size * size
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        result += k * _PENALTY_N4
        return result

    def _add_history(self, hist, run):
        if hist[0] == 0:
            run += self.size
        hist.pop()
        hist.insert(0, run)

    def _count_patterns(self, hist):
        n = hist[1]
        core = n > 0 and hist[2] == hist[4] == hist[5] == n and hist[3] == n * 3
        if not core:
            return 0
        count = 0
        if hist[0] >= n * 4 and hist[6] >= n:
            count += 1
        if hist[6] >= n * 4 and hist[0] >= n:
            count += 1
        return count

    def _terminate_and_count(self, hist, runcolor, run):
        if runcolor:
            self._add_history(hist, run)
            run = 0
        run += self.size
        self._add_history(hist, run)
        return self._count_patterns(hist)


def encode(data, ecl="M", min_version=1, max_version=MAX_VERSION, mask=-1):
    """Encode ``data`` (str or bytes) in byte mode and return a QRCode."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    level = _level_index(ecl)
    if not (MIN_VERSION <= min_version <= max_version <= MAX_VERSION):
        raise ValueError("version range out of bounds")
    if not (mask == -1 or 0 <= mask < 8):
        raise ValueError("mask out of range")

    for version in range(min_version, max_version + 1):
        count_bits = 8 if version <= 9 else 16
        used = 4 + count_bits + len(data) * 8
        if used <= _num_data_codewords(version, level) * 8:
            break
    else:
        raise DataTooLong(f"data does not fit into version {min_version}-{max_version}")

    capacity = _num_data_codewords(version, level) * 8
    bits = []
    for i in range(3, -1, -1):
        bits.append((0x4 >> i) & 1)  # byte mode indicator
    for i in range(count_bits - 1, -1, -1):
        bits.append((len(data) >> i) & 1)
    for byte in data:
        for i in range(7, -1, -1):
            bits.append((byte >> i) & 1)

    bits.extend([0] * min(4, capacity - len(bits)))
    bits.extend([0] * (-len(bits) % 8))
    pad = 0xEC
    while len(bits) < capacity:
        for i in range(7, -1, -1):
            bits.append((pad >> i) & 1)
        pad = 0x11 if pad == 0xEC else 0xEC

    codewords = bytearray(len(bits) // 8)
    for i in range(len(bits)):
        codewords[i >> 3] |= bits[i] << (7 - (i & 7))
    return QRCode(version, LEVELS[level], codewords, mask)


def matrix_rows(qr):
    """Return the symbol as a list of '0'/'1' strings (host tests, logs)."""
    return ["".join("1" if v else "0" for v in row) for row in qr.matrix]
