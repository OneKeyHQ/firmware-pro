"""Library for ShortVec encoding."""
from trezor.utils import BufferReader


def read_length(reader: BufferReader) -> int:
    """Read one canonical compact-u16 length, consuming at most three bytes."""
    length = 0
    for index in range(3):
        byte = reader.get()
        if (index == 2 and byte > 3) or (index != 0 and byte == 0):
            raise ValueError("Invalid compact-u16 length")
        length |= (byte & 0x7F) << (7 * index)
        if not byte & 0x80:
            return length
    raise ValueError("Invalid compact-u16 length")


def encode_length(value: int) -> bytes:
    """Return the serialized length in compact-u16 format."""
    if value < 0 or value > 0xFFFF:
        raise ValueError("Invalid compact-u16 length")
    elems, rem_len = [], value
    while True:
        elem = rem_len & 0x7F
        rem_len >>= 7
        if not rem_len:
            elems.append(elem)
            break
        elem |= 0x80
        elems.append(elem)
    return bytes(elems)
