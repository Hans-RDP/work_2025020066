"""Small ROS1 bag reader sufficient for this assignment (LaserScan/TF/Odometry).

No ROS installation is required. Uses the pure-Python LZ4 frame decoder in
``lz4_frame.py`` to unpack chunk records.
"""
from __future__ import annotations

import struct
from pathlib import Path

from .lz4_frame import decompress


def parse_fields(buf: bytes) -> dict[bytes, bytes]:
    off, n, d = 0, len(buf), {}
    while off < n:
        length = struct.unpack_from("<I", buf, off)[0]
        off += 4
        raw = buf[off:off + length]
        off += length
        key, _, val = raw.partition(b"=")
        d[key] = val
    return d


def _string(buf: bytes, off: int) -> tuple[str, int]:
    n = struct.unpack_from("<I", buf, off)[0]
    off += 4
    return buf[off:off + n].decode("utf-8", "replace"), off + n


def _header(buf: bytes, off: int) -> tuple[dict, int]:
    seq = struct.unpack_from("<I", buf, off)[0]
    sec, nsec = struct.unpack_from("<II", buf, off + 4)
    frame_id, off = _string(buf, off + 12)
    return {"seq": seq, "stamp": sec + nsec * 1e-9,
            "sec": sec, "nsec": nsec, "frame_id": frame_id}, off


def decode_laserscan(buf: bytes) -> dict:
    hdr, off = _header(buf, 0)
    vals = struct.unpack_from("<7f", buf, off)
    off += 28
    n = struct.unpack_from("<I", buf, off)[0]
    off += 4
    ranges = list(struct.unpack_from(f"<{n}f", buf, off))
    off += 4 * n
    m = struct.unpack_from("<I", buf, off)[0]
    off += 4
    intensities = list(struct.unpack_from(f"<{m}f", buf, off)) if m else []
    return {
        "header": hdr,
        "angle_min": vals[0], "angle_max": vals[1],
        "angle_increment": vals[2], "time_increment": vals[3],
        "scan_time": vals[4], "range_min": vals[5], "range_max": vals[6],
        "ranges": ranges, "intensities": intensities,
    }


def decode_tfmessage(buf: bytes) -> dict:
    n = struct.unpack_from("<I", buf, 0)[0]
    off = 4
    transforms = []
    for _ in range(n):
        hdr, off = _header(buf, off)
        child, off = _string(buf, off)
        x, y, z, qx, qy, qz, qw = struct.unpack_from("<7d", buf, off)
        off += 56
        transforms.append({
            "header": hdr, "child_frame_id": child,
            "translation": (x, y, z), "rotation": (qx, qy, qz, qw),
        })
    return {"transforms": transforms}


def decode_odometry(buf: bytes) -> dict:
    hdr, off = _header(buf, 0)
    child, off = _string(buf, off)
    px, py, pz, qx, qy, qz, qw = struct.unpack_from("<7d", buf, off)
    off += 56
    cov = struct.unpack_from("<36d", buf, off)
    off += 36 * 8
    vx, vy, vz, wx, wy, wz = struct.unpack_from("<6d", buf, off)
    off += 48
    cov_twist = struct.unpack_from("<36d", buf, off)
    return {
        "header": hdr, "child_frame_id": child,
        "pose": {"position": (px, py, pz), "orientation": (qx, qy, qz, qw),
                 "covariance": cov},
        "twist": {"linear": (vx, vy, vz), "angular": (wx, wy, wz),
                  "covariance": cov_twist},
    }


DECODERS = {
    "sensor_msgs/LaserScan": decode_laserscan,
    "tf2_msgs/TFMessage": decode_tfmessage,
    "nav_msgs/Odometry": decode_odometry,
}


def read_bag(path: str | Path, wanted_topics: set[str] | None = None):
    """Yield ``(topic, type, header_stamp, decoded_message)`` records."""
    data = Path(path).read_bytes()
    pos = data.index(b"\n") + 1
    connections: dict[int, dict] = {}
    while pos + 8 <= len(data):
        hl = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        header = parse_fields(data[pos:pos + hl])
        pos += hl
        dl = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        payload = data[pos:pos + dl]
        pos += dl
        op = header[b"op"][0]
        if op != 5:
            continue
        raw = decompress(payload) if header.get(b"compression") == b"lz4" else payload
        cp = 0
        while cp + 8 <= len(raw):
            chl = struct.unpack_from("<I", raw, cp)[0]
            cp += 4
            ch = raw[cp:cp + chl]
            cp += chl
            cdl = struct.unpack_from("<I", raw, cp)[0]
            cp += 4
            cd = raw[cp:cp + cdl]
            cp += cdl
            cf = parse_fields(ch)
            cop = cf[b"op"][0]
            if cop == 7:
                conn = int.from_bytes(cf[b"conn"], "little")
                info = parse_fields(cd)
                info["topic"] = info.get(b"topic", b"").decode()
                info["type"] = info.get(b"type", b"").decode()
                connections[conn] = info
            elif cop == 2:
                conn = int.from_bytes(cf[b"conn"], "little")
                info = connections.get(conn)
                if info is None:
                    continue
                topic = info["topic"]
                if wanted_topics and topic not in wanted_topics:
                    continue
                msg_type = info["type"]
                decoder = DECODERS.get(msg_type)
                if decoder is None:
                    continue
                bag_time = None
                if b"time" in cf:
                    sec, nsec = struct.unpack("<II", cf[b"time"])
                    bag_time = sec + nsec * 1e-9
                yield topic, msg_type, bag_time, decoder(cd)
