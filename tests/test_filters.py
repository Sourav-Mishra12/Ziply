import unittest
from pathlib import Path
from filters import search_matches, exclusion_matches

class FilterTests(unittest.TestCase):
    def test_search_case_insensitive(self):
        self.assertTrue(search_matches(Path('Reports/Annual.PDF'), 'annual.pdf'))
        self.assertFalse(search_matches(Path('Reports/Annual.PDF'), 'invoice'))
    def test_extension(self):
        self.assertTrue(exclusion_matches(Path('logs/A.LOG'), ['*.log']))
        self.assertFalse(exclusion_matches(Path('logs/A.txt'), ['*.log']))
    def test_folder_descendant(self):
        self.assertTrue(exclusion_matches(Path('src/node_modules/a.js'), ['node_modules']))
    def test_relative_path(self):
        self.assertTrue(exclusion_matches(Path('src/cache/a.txt'), ['src/cache']))
        self.assertFalse(exclusion_matches(Path('other/cache/a.txt'), ['src/cache']))
    def test_empty_rules(self):
        self.assertFalse(exclusion_matches(Path('a.txt'), ['', '  ']))
