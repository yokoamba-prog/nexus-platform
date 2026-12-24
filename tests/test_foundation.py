import unittest
from pathlib import Path

from nexus import __version__
from nexus.core.paths import get_data_root


class TestNexusFoundation(unittest.TestCase):
    def test_version_exists(self):
        self.assertEqual(__version__, "0.1.0")

    def test_data_root_is_path(self):
        self.assertIsInstance(get_data_root(), Path)


if __name__ == "__main__":
    unittest.main()
