import random

import numpy as np
import pytest

from pro10re import packbits, stream, writer


def esc(cmd: str, data: bytes) -> bytes:
    return b"\x1b(" + cmd.encode() + len(data).to_bytes(2, "little") + data


def test_packbits_roundtrip():
    rng = random.Random(1)
    for _ in range(200):
        n = rng.randint(0, 600)
        data = bytes(rng.choice([0, 0, 0, 0xFF, rng.randint(0, 255)]) for _ in range(n))
        enc = packbits.encode(data)
        dec, used = packbits.decode(enc)
        assert dec == data
        assert used == len(enc)


def test_packbits_line_terminator():
    line1 = packbits.encode(b"\x12\x34\x34\x34") + b"\x80"
    line2 = b"\x80"  # empty line
    buf = line1 + line2
    a, used = packbits.decode(buf, stop_at_0x80=True)
    assert a == b"\x12\x34\x34\x34"
    b, _ = packbits.decode(buf[used:], stop_at_0x80=True)
    assert b == b""


def test_single_line_raster_and_advance():
    job = (
        b"\x1b[K\x02\x00\x00\x0f"
        + esc("d", bytes([2, 0x58, 2, 0x58]))
        + esc("A", b"K" + packbits.encode(b"\xf0\x00")) + b"\r"
        + esc("e", b"\x00\x03")
        + esc("A", b"C" + packbits.encode(b"\x0f")) + b"\r"
        + b"\x0c\x1b@"
    )
    j = stream.parse(job)
    assert j.resolution == (600, 600)
    assert len(j.pages) == 1
    p = j.pages[0]
    assert p.lines["K"][0] == b"\xf0\x00"
    assert p.lines["C"][3] == b"\x0f"
    assert [t.kind for t in j.tokens][-2:] == ["ff", "esc@"]


def test_multiraster_blocks():
    order = "CMk"
    lines_per_block = 2
    hdr = esc("I", b"\x01") + esc("J", bytes([lines_per_block])) + esc("L", order.encode())
    body = b""
    for blk in range(2):
        for ci, ch in enumerate(order):
            data = b""
            for k in range(lines_per_block):
                y = blk * lines_per_block + k
                data += packbits.encode(bytes([ci + 1, y])) + b"\x80"
            body += esc("F", data)
    j = stream.parse(hdr + body + b"\x0c")
    p = j.pages[0]
    assert j.channel_order == order
    for ci, ch in enumerate(order):
        for y in range(4):
            assert p.lines[ch][y] == bytes([ci + 1, y])


def test_bjl_and_xml_blocks():
    buf = (b"\x1b[K\x02\x00\x00\x1fBJLSTART\nControlMode=Common\nBJLEND\n"
           b'<?xml version="1.0"?><cmd><x>1</x></cmd>' + b"\x1b@")
    kinds = [t.kind for t in stream.tokenize(buf)]
    assert kinds == ["esc[", "bjl", "xml", "esc@"]


def test_unpack_bits():
    assert stream.unpack_line(b"\xb4", 2) == [2, 3, 1, 0]
    assert stream.unpack_line(b"\xa5", 4) == [0xA, 0x5]
    assert stream.unpack_line(b"\x80", 1) == [1, 0, 0, 0, 0, 0, 0, 0]


def test_long_command_esc_N_raster_block():
    """PRO-10: ESC (N has a 32-bit length; payload 'F' + lines is a raster block."""
    def esc_n(payload: bytes) -> bytes:
        return b"\x1b(N" + len(payload).to_bytes(4, "little") + payload

    order = "CQ"
    hdr = esc("J", b"\x02") + esc("L", order.encode())
    line = packbits.encode(b"\xc0\x03") + b"\x80"
    body = esc_n(b"F" + line + b"\x80") + esc_n(b"F")  # C: data then empty line; Q: all empty
    toks = stream.tokenize(hdr + body + b"\x0c")
    assert [t.kind for t in toks] == ["esc(", "esc(", "esc(", "esc(", "ff"]
    j = stream.parse(hdr + body + b"\x0c")
    assert j.pages[0].lines["C"][0] == b"\xc0\x03"
    assert j.pages[0].lines["C"][1] == b""
    assert "Q" not in j.pages[0].lines


def test_packed_formats():
    # 3 pixels of 6 levels per byte (ESC (t info 0x24), Canon code: bits 0-4 are
    # base-3 digits per pixel, bits 7/6/5 add 3 to pixels 0/1/2
    f = stream.PixFmt.parse("4/6")
    assert f.per_byte == 3 and f.max_value == 5
    assert list(stream.unpack_np(bytes([13, 9, 26]), f)) == [1, 1, 1, 1, 0, 0, 2, 2, 2]
    # Canon's ramps step through these groups in order (every arrangement of each)
    groups = {(2, 2, 3): [56, 84, 136], (2, 3, 3): [114, 166, 194], (3, 3, 3): [224],
              (3, 3, 4): [225, 227, 233], (3, 4, 4): [228, 234, 236], (4, 4, 4): [237]}
    for levels, codes in groups.items():
        for c in codes:
            px = list(stream.unpack_np(bytes([c]), f))
            assert sorted(px) == list(levels)
            assert writer.pack_row(np.array(px), f) == bytes([c])
    every = np.array([[a, b, c] for a in range(6) for b in range(6) for c in range(6)]).ravel()
    packed = writer.pack_row(every, f)
    assert len(set(packed)) == 216 and list(stream.unpack_np(packed, f)) == list(every)
    with pytest.raises(ValueError):
        stream.unpack_np(bytes([27]), f)
    # 5 pixels of 3 levels per byte (info 0x22)
    f = stream.PixFmt.parse("2/3")
    assert f.per_byte == 5
    assert list(stream.unpack_np(bytes([81 * 2 + 27 * 1 + 1]), f)) == [2, 1, 0, 0, 1]
    # ESC (t slot decoding
    assert stream.PixFmt.from_slot({"bits": 4, "packed": True, "levels": 6}) == f.__class__(4, 6, 6)
    assert stream.PixFmt.from_slot({"bits": 2, "packed": False, "levels": 3}).per_byte == 4


def test_multiraster_advance_counts_blocks():
    """With ESC (I 01, ESC (e skips whole blocks (PRO-10 captures, Gutenprint top margin)."""
    hdr = esc("I", b"\x01") + esc("J", b"\x08") + esc("L", b"K")
    line = packbits.encode(b"\xff") + b"\x80"
    j = stream.parse(hdr + esc("e", b"\x00\x03") + esc("F", line * 8) + b"\x0c")
    assert min(j.pages[0].lines["K"]) == 24


def test_rewrite_strip_xml_esc_f_and_shift(tmp_path):
    from pro10re import cli

    def esc_n(payload: bytes) -> bytes:
        return b"\x1b(N" + len(payload).to_bytes(4, "little") + payload

    line = packbits.encode(b"\xff") + b"\x80"
    job = (b'<?xml version="1.0"?><cmd><x/></cmd>'
           + esc("I", b"\x01") + esc("J", b"\x02") + esc("e", b"\x00\x05") + esc("L", b"K")
           + esc_n(b"F" + line * 2) + esc_n(b"F") + b"\x0c\x1b@")
    src, dst = tmp_path / "a.prn", tmp_path / "b.prn"
    src.write_bytes(job)
    cli.main(["rewrite", str(src), str(dst), "--strip-xml", "--esc-f", "--top-shift", "-3"])
    out = dst.read_bytes()
    assert b"<?xml" not in out and b"\x1b(N" not in out
    j = stream.parse(out)
    assert [t.cmd for t in j.tokens if t.kind == "esc("][-2:] == ["F", "F"]
    assert min(j.pages[0].lines["K"]) == 4  # (5 - 3) blocks * 2 lines
    assert j.pages[0].lines["K"][6] == b""  # filled empty block decodes as blank lines


def test_writer_build_job_roundtrip():
    """The writer's raster parses back to the planes it was given, in both framings."""
    import numpy as np
    from pro10re import writer

    def esc_n(payload: bytes) -> bytes:
        return b"\x1b(N" + len(payload).to_bytes(4, "little") + payload

    lpb = 4
    template = (b'<?xml version="1.0"?><cmd><start/></cmd>'
                + esc("t", b"\x80\x80\x01" + b"\x02\x00\x04" * 2 + b"\x02\x00\x03")
                + esc("I", b"\x01") + esc("J", bytes([lpb])) + esc("e", b"\x00\x01")
                + esc("L", b"CkP") + esc_n(b"F") * 3 + b"\x0c\x1b@"
                + b'<?xml version="1.0"?><cmd><end/></cmd>')
    rng = np.random.default_rng(3)
    planes = {"C": np.zeros((30, 21), np.uint8), "k": np.zeros((30, 17), np.uint8)}
    planes["C"][9:14] = rng.integers(0, 4, (5, 21))     # starts in block 2: top skip of 2
    planes["k"][20:27, 3:9] = rng.integers(0, 4, (7, 6))  # blank block 4 in between
    planes["P"] = np.zeros((30, 5), np.uint8)
    planes["P"][26, 4] = 2
    for framing in ("canon", "gutenprint"):
        out = writer.build_job(template, planes, framing=framing)
        assert out.startswith(b"<?xml") and out.endswith(b"<end/></cmd>")
        got = writer.planes_of(stream.parse(out))
        for ch, a in planes.items():
            b = got[ch]
            h, w = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
            assert np.array_equal(np.pad(a, ((0, h - a.shape[0]), (0, w - a.shape[1]))),
                                  np.pad(b, ((0, h - b.shape[0]), (0, w - b.shape[1])))), (framing, ch)
    stripped = writer.build_job(template, planes, strip_xml=True)
    assert b"<?xml" not in stripped and stripped.endswith(b"\x0c\x1b@")
    try:
        writer.build_job(template, {"P": np.full((4, 4), 3, np.uint8)})
    except ValueError:
        pass
    else:
        raise AssertionError("level 3 must be refused for a 3-level channel")
