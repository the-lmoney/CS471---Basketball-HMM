"""Protect every original README byte, including its final newline."""
import subprocess
import unittest

from scripts.verify_readme import MARKER, STARTING_SHA, verify


class ReadmeGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = subprocess.check_output(["git", "show", f"{STARTING_SHA}:README.md"])

    def test_original_and_one_insertion_allowed(self):
        verify(self.original, self.original)
        verify(self.original, self.original.replace(MARKER, b"## Limitations\n\nMeasured limits.\n\n" + MARKER, 1))

    def test_prefix_edit_rejected(self):
        with self.assertRaises(AssertionError):
            verify(self.original, self.original.replace(b"Setup", b"New setup", 1))

    def test_suffix_spelling_and_final_newline_protected(self):
        for edited in (self.original.replace(b"collabored", b"collaborated"), self.original.rstrip(b"\n")):
            with self.assertRaises(AssertionError):
                verify(self.original, edited)

    def test_second_section_rejected(self):
        with self.assertRaises(AssertionError):
            verify(self.original, self.original.replace(MARKER, b"## Limitations\n\nLimits.\n\n## Other\n\n" + MARKER, 1))


if __name__ == "__main__":
    unittest.main()
