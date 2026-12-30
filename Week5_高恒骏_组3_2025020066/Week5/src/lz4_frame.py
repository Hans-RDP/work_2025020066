"""Minimal pure-Python LZ4 frame decoder (no external dependencies)."""
from __future__ import annotations

import struct


def _decode_block(src: bytes, dst: bytearray | None = None) -> bytes:
    out = bytearray() if dst is None else dst
    i, n = 0, len(src)
    while i < n:
        token = src[i]
        i += 1
        lit_len = token >> 4
        if lit_len == 15:
            while True:
                b = src[i]
                i += 1
                lit_len += b
                if b != 255:
                    break
        out += src[i:i + lit_len]
        i += lit_len
        if i >= n:
            break
        offset = src[i] | (src[i + 1] << 8)
        i += 2
        if offset == 0:
            raise ValueError("invalid LZ4 match offset 0")
        match_len = (token & 0x0F) + 4
        if token & 0x0F == 15:
            while True:
                b = src[i]
                i += 1
                match_len += b
                if b != 255:
                    break
        start = len(out) - offset
        if start < 0:
            raise ValueError("LZ4 match offset before start of output")
        for _ in range(match_len):
            out.append(out[start])
            start += 1
    return bytes(out)


def decompress(data: bytes) -> bytes:
    """Decode a concatenation of LZ4 frames into one bytes object."""
    result = bytearray()
    pos = 0
    n = len(data)
    while pos < n:
        magic = data[pos:pos + 4]
        if magic != b"\x04\x22\x4d\x18":
            raise ValueError(f"not an LZ4 frame at offset {pos}: {magic!r}")
        pos += 4
        flg = data[pos]
        bd = data[pos + 1]
        pos += 2
        version = (flg >> 6) & 0x03
        if version != 1:
            raise ValueError(f"unsupported LZ4 frame version {version}")
        block_independent = bool(flg & 0x20)
        block_checksum = bool(flg & 0x10)
        content_size = bool(flg & 0x08)
        content_checksum = bool(flg & 0x04)
        dict_id = bool(flg & 0x01)
        content_size_value = None
        if content_size:
            content_size_value = struct.unpack_from("<Q", data, pos)[0]
            pos += 8
        if dict_id:
            pos += 4
        pos += 1  # header checksum

        frame_out = bytearray()
        while True:
            block_size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            if block_size == 0:
                break
            uncompressed = bool(block_size & 0x80000000)
            block_size &= 0x7FFFFFFF
            block = data[pos:pos + block_size]
            pos += block_size
            if block_checksum:
                pos += 4
            if uncompressed:
                frame_out += block
            else:
                # Valid independent blocks never reference earlier blocks, so
                # decoding into the frame buffer works for both modes.
                _decode_block(block, frame_out)
        if content_checksum:
            pos += 4
        if content_size_value is not None and len(frame_out) != content_size_value:
            raise ValueError("LZ4 content size mismatch")
        result += frame_out
    return bytes(result)
