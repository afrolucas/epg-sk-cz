import sys, tempfile, unittest, gzip
from pathlib import Path
from datetime import datetime, timezone
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import epg
class Merge(unittest.TestCase):
    def test_merge(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            def write(name,items):
                rt=ET.Element('tv')
                for t,a,b,title,desc in items:
                    p=ET.SubElement(rt,'programme',channel=t,start=a,stop=b)
                    ET.SubElement(p,'title').text=title
                    ET.SubElement(p,'desc').text=desc
                f=base/name;ET.ElementTree(rt).write(f,encoding='utf-8');return f
            t='TA3.sk@SD'; u='CT1.cz@SD'
            a='20261222090000 +0000';b='20261222100000 +0000';c='20261222110000 +0000'
            f=write('a.xml',[(t,a,b,'Správy','Aktuálne správy'),(t,a,b,'Dup','')])
            g=write('b.xml',[(t,a,b,'Iný zdroj',''),(t,b,c,'Ďalší','který může přinést informace a další nové zprávy'),(u,a,b,'Události','')])
            h=write('c.xml',[(t,b,c,'Nesprávný jazyk',''),('Other.us@SD',a,b,'Other','')])
            out=base/'out'
            stats=epg.merge({t:'TA3',u:'ČT1'},[('mujtvprogram.cz','sk',f),('webtv.sk','sk',g),('m.tv.sms.cz','cs',h)],out,datetime(2026,12,22,8,tzinfo=timezone.utc))
            self.assertEqual(stats['programmes'],2)
            root=ET.parse(out/'guide.xml').getroot()
            self.assertEqual([p.findtext('title') for p in root.findall('programme')],['Správy','Ďalší'])
            self.assertIsNone(root.findall('programme')[1].find('desc'))
            self.assertEqual(gzip.decompress((out/'guide.xml.gz').read_bytes()),(out/'guide.xml').read_bytes())
    def test_playlist(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x';f.write_text('#EXTM3U\n#EXTINF:-1 tvg-id="TA3.sk@SD",TA3\n#EXTINF:-1 tvg-id="TA3.sk@SD",duplicate\n#EXTINF:-1 tvg-id="A.us@SD",other\n')
            self.assertEqual(epg.playlist(f),{'TA3.sk@SD':'TA3'})
    def test_timestamp(self):
        self.assertEqual(epg.ts('20261222100000 +0100').hour,9)
        self.assertIsNone(epg.ts('invalid'))
if __name__=='__main__':unittest.main()
