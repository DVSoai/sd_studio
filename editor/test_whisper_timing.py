import unittest
from review_transcribe import timed_rows


class Tokens:
    def token_to_id(self, name):
        assert name == "<|notimestamps|>"
        return 50363

    def decode(self, ids, skip_special_tokens):
        return "".join({1:"Xin", 2:"chào"}[i] for i in ids)


class TimingTests(unittest.TestCase):
    def test_numeric_ticks_with_gap_and_clip_limit(self):
        ids = [50364, 1, 50414, 50424, 2, 50564]
        self.assertEqual(timed_rows(Tokens(), ids, 500, 2500),
                         [(500, 1500, "Xin"), (1700, 3000, "chào")])

    def test_no_end_marker(self):
        self.assertEqual(timed_rows(Tokens(), [50369, 1], 0, 700), [(100, 700, "Xin")])


if __name__ == "__main__":
    unittest.main()
