import unittest

from renogy_shunt.parser import EXPECTED_LENGTH, LIVE_HEADER, FrameAssembler, parse_live_frame


def frame(voltage=26.4, current=-1.0, soc=80.0, temperature=31.6):
    payload = bytearray(EXPECTED_LENGTH)
    payload[:4] = LIVE_HEADER
    payload[21:24] = int(current * 1000).to_bytes(3, "big", signed=True)
    payload[25:28] = int(voltage * 1000).to_bytes(3, "big")
    payload[34:36] = int(soc * 10).to_bytes(2, "big")
    payload[66:68] = int(temperature * 10).to_bytes(2, "big")
    return bytes(payload)


class ParserTests(unittest.TestCase):
    def test_parses_live_telemetry(self):
        self.assertEqual(parse_live_frame(frame())["voltage"], 26.4)
        self.assertEqual(parse_live_frame(frame())["current"], -1.0)
        self.assertEqual(parse_live_frame(frame())["soc"], 80.0)

    def test_reassembles_fragmented_notifications(self):
        payload = frame()
        assembler = FrameAssembler()
        self.assertEqual(assembler.feed(payload[:37]), [])
        self.assertEqual(assembler.feed(payload[37:]), [payload])

    def test_rejects_non_live_frame(self):
        self.assertIsNone(parse_live_frame(b"bad frame"))

    def test_soc_is_big_endian_tenths(self):
        payload = frame(soc=70.0)
        self.assertEqual(payload[34:36], bytes.fromhex("02bc"))
        self.assertEqual(parse_live_frame(payload)["soc"], 70.0)


if __name__ == "__main__":
    unittest.main()
