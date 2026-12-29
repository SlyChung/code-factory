"""v2.0.0 (part 6, K1): the write fence knows every command of `factory` by name (hook.py's FACTORY_COMMANDS), as one it does not
know is refused to the millwright.

    python3 -m unittest discover -s tests -p 'test_factory_words.py'
"""
import importlib.util
import os
import sys
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Words(unittest.TestCase):
    def test_the_fence_knows_the_commands_there_are(self):
        sys.path[:0] = [os.path.join(KIT, "bin"), os.path.join(KIT, "hooks")]
        import factorycli
        spec = importlib.util.spec_from_file_location("the_fence", os.path.join(KIT, "hooks", "write_fence", "hook.py"))
        fence = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fence)
        self.assertEqual(sorted(fence.FACTORY_COMMANDS), sorted(set(factorycli.COMMANDS) | {"-h", "--help"}))


if __name__ == "__main__":
    unittest.main()
