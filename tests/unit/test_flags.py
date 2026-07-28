from __future__ import absolute_import

from airport_repl.flags import CONFIRMED, TENTATIVE, bit_observation, decode_bitfield


def test_decode_preserves_unknown_bits_and_order():
    rules = [
        (0x04, 0x04, "second", 20, TENTATIVE, "OBS-002"),
        (0x03, 0x01, "first", 10, CONFIRMED, "OBS-001"),
    ]
    result = decode_bitfield(0x0D, rules, width=8)
    assert result.labels == ["first", "second"]
    assert result.known_mask == 0x07
    assert result.unknown_bits == 0x08


def test_multi_bit_enum_rule_is_exact():
    rules = [
        (0x03, 0x01, "mode-one", 10, CONFIRMED, "OBS-001"),
        (0x03, 0x02, "mode-two", 20, CONFIRMED, "OBS-002"),
    ]
    assert decode_bitfield(0x01, rules, width=8).labels == ["mode-one"]
    assert decode_bitfield(0x02, rules, width=8).labels == ["mode-two"]


def test_bit_observation_reports_hex_binary_and_residual_bits():
    observed = bit_observation(0x0D, width=8, known_mask=0x07)
    assert observed["hex"] == "0x0d"
    assert observed["binary"] == "00001101"
    assert observed["bits_set"] == [0, 2, 3]
    assert observed["residual_bits"] == 0x08
    assert observed["residual_bits_set"] == [3]
