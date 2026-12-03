import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_ui


class FontCompat(unittest.TestCase):
    def test_unaffected_helper_is_passed_through_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'Timer.cs'); path.write_text('class T {}')
            self.assertEqual(build_ui.compatible_helpers([path], Path(d, 'out')), [path])
            self.assertFalse(Path(d, 'out').exists())

    def test_unpinned_or_unknown_helper_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('Ui.cs', 'Other.cs'):
                path = Path(d, name); path.write_bytes(b'x=' + build_ui.REMOVED_FONT_CALL + b';')
                with self.assertRaises(ValueError):
                    build_ui.compatible_helpers([path], Path(d, 'out'))

    def test_pinned_helper_is_copied_without_editing_the_sdk(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d, 'Ui.cs'); original = b'x=' + build_ui.REMOVED_FONT_CALL + b';'
            path.write_bytes(original)
            saved = build_ui.FONT_HELPERS
            build_ui.FONT_HELPERS = {'Ui.cs': (build_ui.sha(path), 'label.Font')}
            try:
                copy, = build_ui.compatible_helpers([path], Path(d, 'out'))
            finally:
                build_ui.FONT_HELPERS = saved
            self.assertEqual(copy.read_bytes(), b'x=label.Font;')
            self.assertEqual(path.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
