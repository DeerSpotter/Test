"""Process-local whole-section reuse for trusted deterministic decoders."""

from collections import OrderedDict
from hashlib import sha256


class SectionCache:
    """One decoder per instance. Keep the cache inside the trusted decoder.

    Decoder contract: decode(section, incoming_state, offset, external_inputs)
    returns (serialized_result, serialized_outgoing_state). All blobs are bytes.
    Callers own complete, deterministic state serialization and context capture.
    Unknown state means bypass=True. Never store grants or authorization decisions.
    """

    def __init__(self, decode, version, capacity=32):
        if (
            not callable(decode)
            or not isinstance(version, str)
            or not version.strip()
            or capacity < 1
        ):
            raise ValueError("Supply decoder, version and positive capacity")
        self._decode = decode
        self._version = version
        self._capacity = capacity
        self._entries = OrderedDict()

    def clear(self):
        self._entries.clear()

    def read(self, section, incoming_state, offset, external_inputs, *, bypass=False):
        if type(offset) is not int or offset < 0:
            raise ValueError("Invalid section offset")
        blobs = (section, incoming_state, external_inputs)
        if any(type(x) is not bytes for x in blobs):
            raise TypeError("Serialize all inputs to immutable bytes")
        args = section, incoming_state, offset, external_inputs
        if bypass:
            return self._decode(*args)
        key = (self._version, offset, *(sha256(x).digest() for x in blobs))
        if key in self._entries:
            self._entries.move_to_end(key)
            return self._entries[key]
        result = self._decode(*args)
        if (
            type(result) is not tuple
            or len(result) != 2
            or any(type(x) is not bytes for x in result)
        ):
            raise TypeError("Expected immutable result and outgoing state")
        self._entries[key] = result
        if len(self._entries) > self._capacity:
            self._entries.popitem(last=False)
        return result
