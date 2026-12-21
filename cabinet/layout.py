"""Проверка одноцветной развёртки. Исходные файлы клиента сервер не принимает."""
import base64
import binascii
import json
import struct
import zlib
from urllib.parse import urlsplit

W, H = 3142, 350
N = (W*H + 7)//8
SIGNS = ("none", "heart", "logo", "qr")
COLORS = ("#963a2a", "#1a573f", "#234679", "#292728")


def read_layout(source):
    if not isinstance(source, str) or len(source) > 195000:
        raise ValueError()
    obj = json.loads(source)
    if type(obj) is not dict or [obj.get(k) for k in ("version","width","height")] != [1,W,H]:
        raise ValueError()
    result = dict(version=1, width=W, height=H)
    for k, size in (("line1",38), ("line2",38), ("url",250)):
        text = obj.get(k,"")
        if type(text) is not str or len(text)>size or (text and not text.isprintable()):
            raise ValueError()
        result[k] = text.strip()
    for k in ("left","right"):
        if obj.get(k) not in SIGNS:
            raise ValueError()
        result[k] = obj[k]
    if "qr" in (result["left"], result["right"]):
        url = urlsplit(result["url"])
        if url.scheme not in ("https","http") or not url.hostname or url.username or url.password:
            raise ValueError()
    else:
        result["url"] = ""
    if obj.get("color") not in COLORS or type(obj.get("caps")) is not bool:
        raise ValueError()
    result.update(color=obj["color"], caps=obj["caps"])
    raw = obj.get("mask")
    if type(raw) is not str or len(raw) != 4*((N+2)//3):
        raise ValueError()
    bits = base64.b64decode(raw, validate=True)
    if len(bits)!=N or bits[-1]&15 or any(bits[:W//8]) or any(bits[-W//8:]):
        raise ValueError()
    num = int.from_bytes(bits,"big") >> 4
    if num.bit_count()<100 or (num ^ (num>>1)).bit_count()>64000:
        raise ValueError()
    if any((num & edge) for edge in EDGES):
        raise ValueError()
    result["mask"] = raw
    return result


# Между началом и концом оборота нужен зазор
EDGES = [int(("1"+"0"*(W-2)+"1")*H,2)]


def preview(layout):
    """Однобитный PNG из проверенной маски без декодирования вложений."""
    def pack(value):
        return struct.pack(">I",value)
    def chunk(tag, data):
        return pack(len(data))+tag+data+pack(binascii.crc32(tag+data))
    colors = bytes.fromhex("fffdfa"+layout["color"][1:])
    num = int.from_bytes(base64.b64decode(layout["mask"]),"big") >> 4
    line = (1<<W)-1
    rows = [b"\0"+(((num>>(i*W))&line)<<2).to_bytes((W+7)//8,"big") for i in reversed(range(H))]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",pack(W)+pack(H)+bytes([1,3,0,0,0]))
            +chunk(b"PLTE",colors)+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b""))
