"""Synthetic summary fixtures only. No sockets or timing runs."""

import unittest
from summarize_trials import summarize


def rows():
    return [
        dict(
            trace=t,
            predict=m,
            replicate=i,
            issuer_counts={"setup_early": 0, "authority_early": 0},
            median_wait_ms=1,
            p95_wait_ms=2.2 if m is True else 2,
            users_s=1,
            loopback_tx=1,
            unused_ciphertext_bytes=0,
            unviewed_plaintext_decryptions=0,
        )
        for t in ("straight", "divergent", "turn_jump")
        for m in (False, True, "ciphertext")
        for i in range(12)
    ]


class SummaryTests(unittest.TestCase):
    def test_threshold(self):
        for result in summarize(rows()):
            self.assertEqual(result["upper_within_five_percent"], result["mode"] is not True)

    def test_duplicate(self):
        data = rows()
        with self.assertRaises(ValueError):
            list(summarize(data + [data[0]]))

    def test_missing_audit(self):
        data = rows()
        del data[0]["issuer_counts"]
        with self.assertRaises(ValueError):
            list(summarize(data))
