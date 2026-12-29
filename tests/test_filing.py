from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from flowdown.batch import preview_batch, expand_urls
from flowdown.engine import Engine, planned_ranges, source_key
from flowdown.filing import normalize


class FilingTests(TestCase):
    def test_order_and_subdomains(self):
        rules = [normalize('*.Example.org', 'PDF, .zip', 'Công việc'),
                 normalize('', 'pdf', 'Sách'), normalize('cdn.example.org', '', 'Dữ liệu')]
        with TemporaryDirectory() as folder:
            text = 'https://cdn.example.org/A.PDF\nhttps://notexample.org/b.pdf\nhttps://cdn.example.org/f.iso\nhttps://example.net/c.mp4'
            jobs = preview_batch(text,folder,organized=True,rules=rules)
            self.assertEqual([p.parent.name for _,p in jobs],['Công việc','Sách','Dữ liệu','Video'])
            self.assertFalse(list(Path(folder).iterdir()))
            self.assertEqual(preview_batch(text,folder,organized=True,rules=rules,
                skip=lambda url:'cdn.' in url), [jobs[1],jobs[3]])

    def test_invalid_rules(self):
        for name in ('..','/tmp','a/b','a\\b','CON','NUL.txt','C:','...',''):
            with self.assertRaises(ValueError):
                normalize('example.org','',name)
        for host in ('https://example.org','u@example.org','a..b'):
            with self.assertRaises(ValueError):
                normalize(host,'pdf','OK')
        with self.assertRaises(ValueError):
            normalize('','','OK')

    def test_duplicate_index_restart_and_rules(self):
        url = 'https://Example.org:443/A/file.zip?key=SECRET#1'
        other = 'https://example.org/A/file.zip?key=SECRET#2'
        self.assertEqual(expand_urls(url+'\n'+other),[url.split('#')[0]])
        self.assertNotEqual(source_key(url),source_key(other.replace('SECRET','changed')))
        with TemporaryDirectory() as folder:
            root = Path(folder)
            e = Engine(root)
            try:
                e.save_folder_rules([['example.org','zip','Công việc']])
                key = e.add(url,root/'file.zip',start=False,balance=True)
                self.assertEqual(e.duplicate(other)['id'],key)
                self.assertFalse(e.duplicate(other.replace('/A/','/a/')))
            finally:
                e.close()
            self.assertNotIn(b'SECRET',(root/'library.sqlite3').read_bytes())
            e = Engine(root)
            try:
                self.assertEqual(e.duplicate(other)['id'],key)
                self.assertEqual(e.folder_rules()[0][-1],'Công việc')
                self.assertEqual(e._get(key)['balance'],1)
                e.remove(key)
                self.assertIsNone(e.duplicate(url))
            finally:
                e.close()

    def test_range_plan(self):
        for size, connections, balance, count in [(3000,16,True,1),(16<<20,4,False,4),
                                                (16<<20,4,True,8),(64<<20,16,True,32)]:
            spans = planned_ranges(size,connections,balance)
            self.assertEqual(len(spans),count)
            self.assertEqual([x for x,y in spans]+[size],[0]+[y+1 for x,y in spans])
