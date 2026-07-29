"""Parser for documented-by-capture Renogy Smart Shunt 300 live frames."""

from __future__ import annotations

LIVE_HEADER = bytes.fromhex("42570119")
EXPECTED_LENGTH = 110
MINIMUM_LENGTH = 28


def _number(data: bytes, offset: int, size: int, *, signed: bool = False, scale: float = 1.0):
    if len(data) < offset + size:
        return None
    return int.from_bytes(data[offset : offset + size], "big", signed=signed) * scale


def parse_live_frame(frame: bytes) -> dict | None:
    """Return telemetry from a valid live frame, otherwise ``None``.

    Field offsets are empirical and deliberately guarded by plausibility checks.
    This prevents malformed BLE traffic from becoming a battery reading.
    """
    if len(frame) < MINIMUM_LENGTH or not frame.startswith(LIVE_HEADER):
        return None

    voltage = _number(frame, 25, 3, scale=0.001)
    current = _number(frame, 21, 3, signed=True, scale=0.001)
    if voltage is None or current is None or not 6 <= voltage <= 80 or abs(current) > 500:
        return None

    power = round(voltage * current, 2)
    if abs(power) > 10_000:
        return None

    soc = _number(frame, 34, 2, scale=0.1)
    temperature = _number(frame, 66, 2, scale=0.1)
    starter_voltage = _number(frame, 30, 2, scale=0.001)

    return {
        "voltage": round(voltage, 3),
        "current": round(current, 3),
        "power": power,
        "soc": round(soc, 1) if soc is not None and 0 <= soc <= 100 else None,
        "starter_voltage": round(starter_voltage, 3) if starter_voltage is not None else None,
        "temperature": round(temperature, 1) if temperature is not None and -40 <= temperature <= 100 else None,
        "frame_length": len(frame),
    }


class FrameAssembler:
    """Reassemble fragmented notifications and return complete live frames."""

    def __init__(self, expected_length: int = EXPECTED_LENGTH):
        self.expected_length = expected_length
        self._buffer = bytearray()

    def feed(self, chunk: bytes) -> list[bytes]:
        self._buffer.extend(chunk)
        frames: list[bytes] = []
        while True:
            start = self._buffer.find(LIVE_HEADER)
            if start < 0:
                self._buffer[:] = self._buffer[-len(LIVE_HEADER) + 1 :]
                break
            if len(self._buffer) - start < self.expected_length:
                if start:
                    del self._buffer[:start]
                break
            frames.append(bytes(self._buffer[start : start + self.expected_length]))
            del self._buffer[: start + self.expected_length]
        return frames
