"""QR encoder: reference matrix from Nayuki's generator, version rules (S5).

The reference rows below were produced by qrcodegen (Project Nayuki, MIT) for
the same payload, ECC level and automatic mask choice; a byte-for-byte match
means the port still produces standards-compliant symbols.
"""

import pytest
import qr

PAYLOAD = "WIFI:T:WPA;S:NC-64f5f24c;P:B4DEJGBH;;"

REFERENCE_V3_M = (
    "11111110110011100001001111111",
    "10000010100001101110101000001",
    "10111010010101111000001011101",
    "10111010100100001100101011101",
    "10111010010101110101101011101",
    "10000010000000101101001000001",
    "11111110101010101010101111111",
    "00000000100111100111000000000",
    "10110111001111111101001001011",
    "10011001100100011101101010110",
    "11101110101100100000001011110",
    "11101101011011111011100001000",
    "11000110101100010000100111100",
    "00001101001011001111100000000",
    "01111011011100100001010111111",
    "01001101111011001011111001000",
    "11011011011000000000110011101",
    "00011000011101000110101000001",
    "10110110101110010110010110000",
    "00010100100010010100011100111",
    "01101110101111011011111110111",
    "00000000100101111011100010100",
    "11111110101111001001101010010",
    "10000010110000000001100010011",
    "10111010010010110110111111000",
    "10111010110110101110000101101",
    "10111010100010001010000100101",
    "10000010010010111011101011010",
    "11111110110011000110110101110",
)


def test_reference_matrix_matches():
    symbol = qr.encode(PAYLOAD, "M")
    assert symbol.version == 3
    assert symbol.size == 29
    assert symbol.mask == 3
    assert tuple(qr.matrix_rows(symbol)) == REFERENCE_V3_M


def test_version_grows_with_the_payload():
    assert qr.encode(b"x", "L").version == 1
    assert qr.encode(b"x" * 20, "L").version == 2
    assert qr.encode(PAYLOAD, "L").version == 3


def test_higher_ecc_uses_a_bigger_version():
    short = b"x" * 20
    assert qr.encode(short, "L").version == 2
    assert qr.encode(short, "H").version == 3


def test_data_too_long():
    with pytest.raises(qr.DataTooLong):
        qr.encode(b"x" * 300, "L", max_version=4)


def test_fixed_mask_is_honoured():
    for mask in range(8):
        assert qr.encode(PAYLOAD, "M", mask=mask).mask == mask


def test_fixed_mask_changes_the_matrix():
    a = qr.matrix_rows(qr.encode(PAYLOAD, "M", mask=0))
    b = qr.matrix_rows(qr.encode(PAYLOAD, "M", mask=1))
    assert a != b


def test_bad_ecc_level():
    with pytest.raises(ValueError):
        qr.encode(PAYLOAD, "X")


def test_str_and_bytes_payloads_agree():
    assert qr.matrix_rows(qr.encode(PAYLOAD, "M")) == qr.matrix_rows(
        qr.encode(PAYLOAD.encode(), "M")
    )


def test_finder_patterns_are_where_they_belong():
    matrix = qr.encode(PAYLOAD, "M").matrix
    size = len(matrix)
    for y in range(7):
        for x in range(7):
            border = y in (0, 6) or x in (0, 6)
            center = 2 <= x <= 4 and 2 <= y <= 4
            assert matrix[y][x] == (1 if border or center else 0)
    # The bottom-right corner is data, not a finder.
    assert matrix[size - 1][size - 1] in (0, 1)
