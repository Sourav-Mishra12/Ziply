import tempfile
import unittest
from pathlib import Path
from threading import Event
from zipfile import ZipFile
from archive import scan, create_archive, Cancelled

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base/'source'
        self.root.mkdir()
        (self.root/'hello.txt').write_text('hello'*100)
        (self.root/'empty').mkdir()
        (self.root/'skip.txt').write_text('skip')
        self.stop = Event()
        self.records, _ = scan(self.root,self.stop)
        self.out = self.base/'result.zip'
    def test_selection(self):
        selected = [r for r in self.records if r[0].name != 'skip.txt']
        self.assertEqual(create_archive(self.root,self.out,selected,6,self.stop)[0],1)
        with ZipFile(self.out) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()),{'source/','source/empty/','source/hello.txt'})
            self.assertEqual(z.read('source/hello.txt'),b'hello'*100)
    def test_cancel(self):
        def progress(*args): self.stop.set()
        with self.assertRaises(Cancelled): create_archive(self.root,self.out,self.records,6,self.stop,progress)
        self.assertFalse(self.out.exists())
        self.assertFalse(list(self.base.glob('.ziply-*')))
    def test_no_overwrite(self):
        self.out.write_bytes(b'original')
        with self.assertRaises(FileExistsError): create_archive(self.root,self.out,self.records,6,self.stop)
        self.assertEqual(self.out.read_bytes(),b'original')
    def test_inside_source(self):
        with self.assertRaises(ValueError): create_archive(self.root,self.root/'bad.zip',self.records,6,self.stop)
    def test_changed_file(self):
        (self.root/'hello.txt').write_text('changed')
        with self.assertRaises(OSError): create_archive(self.root,self.out,self.records,6,self.stop)
        self.assertFalse(self.out.exists())
    def test_traversal(self):
        with self.assertRaises(ValueError): create_archive(self.root,self.out,[(Path('../other'),False,0)],6,self.stop)
    def test_empty_selection(self):
        with self.assertRaises(ValueError): create_archive(self.root,self.out,[],6,self.stop)
    def test_late_collision(self):
        def progress(*args): self.out.write_bytes(b'other')
        with self.assertRaises(FileExistsError): create_archive(self.root,self.out,self.records,6,self.stop,progress)
        self.assertEqual(self.out.read_bytes(),b'other')
if __name__ == '__main__': unittest.main()
