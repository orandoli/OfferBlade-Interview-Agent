import unittest
from unittest.mock import patch

import main


class FakeStream:
    def __init__(self):
        self.reconfigure_kwargs = None

    def reconfigure(self, **kwargs):
        self.reconfigure_kwargs = kwargs


class MainConsoleTests(unittest.TestCase):
    def test_configure_console_output_uses_replacement_errors(self):
        stdout = FakeStream()
        stderr = FakeStream()

        with patch.object(main.sys, "stdout", stdout), patch.object(main.sys, "stderr", stderr):
            main.configure_console_output()

        self.assertEqual(stdout.reconfigure_kwargs, {"encoding": "utf-8", "errors": "replace"})
        self.assertEqual(stderr.reconfigure_kwargs, {"encoding": "utf-8", "errors": "replace"})


if __name__ == "__main__":
    unittest.main()
