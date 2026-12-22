#!/usr/bin/env python3
"""Inventory, guarded grabbing and XMLTV merge. Python 3.11+, no third-party deps."""
import argparse, csv, gzip, json, os, re, subprocess, sys
from collections import defaultdict, Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET
from urllib.request import urlopen
ROOT = Path(__file__).resolve().parents[1]
SET = json.loads((ROOT/'config/settings.json').read_text())
MANUAL = json.loads((ROOT/'config/manual.json').read_text())
ID = re.compile(r'^.+\.(sk|cz)(?:@[^"]+)?$')
def lang(cid): return 'sk' if ID.fullmatch(cid)[1]=='sk' else 'cs'
def playlist(path):
    result={}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        if not line.startswith('#EXTINF:'): continue
        m=re.search(r'tvg-id="([^"]+)"',line)
        if m and ID.fullmatch(m[1]):
            result.setdefault(m[1],line.rsplit(',',1)[-1].strip())
    if not result: raise ValueError('No SK/CZ IDs: check playlist')
    return result
def scan(upstream, ids):
    out=defaultdict(list); inventory=Counter()
    for f in sorted((upstream/'sites').rglob('*.channels.xml')):
        for c in ET.parse(f).getroot().findall('channel'):
            a=c.attrib; site=a.get('site'); sid=a.get('site_id'); xml=a.get('xmltv_id'); lc=a.get('lang')
            if not (site and sid and lc): continue
            inventory[(site,lc,'rows')]+=1
            targets=[]
            if xml in ids: targets.append((xml,'exact'))
            # Only HD/SD variants of the same feed; never alias regional editions.
            if xml and xml.endswith(('@SD','@HD')):
                for variant in ('@SD','@HD'):
                    t=xml.rsplit('@',1)[0]+variant
                    if t in ids and t!=xml: targets.append((t,'HD/SD alias'))
            targets += [(t,'manual') for t,v in MANUAL.get(site,{}).items() if v==sid and t in ids and not xml]
            for t,kind in targets:
                row=dict(site=site,site_id=sid,lang=lc,xmltv_id=t,name=(c.text or ids[t]).strip(),match=kind)
                out[t].append(row)
                inventory[(site,lc,kind)]+=1
    for t,rs in out.items():
        seen=set(); out[t]=[r for r in rs if not ((k:=(r['site'],r['site_id'],r['lang'])) in seen or seen.add(k))]
    return out,inventory
def rank(cid,r):
    return (r['lang']!=lang(cid), SET['sources'].index(r['site']) if r['site'] in SET['sources'] else 999, {'exact':0,'HD/SD alias':1,'manual':2}[r['match']],r['site_id'])
def plan(upstream, ids, dest):
    dest.mkdir(parents=True,exist_ok=True)
    candidates,inv=scan(upstream,ids)
    for t in candidates: candidates[t].sort(key=lambda r:rank(t,r))
    (dest/'candidates.json').write_text(json.dumps(candidates,ensure_ascii=False,indent=2))
    with (dest/'coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['tvg-id','name','preferred_lang','exact_any','preferred_candidate','all_candidates'])
        for t,n in sorted(ids.items()):
            rs=candidates[t]; pref=[r for r in rs if r['lang']==lang(t) and r['site'] in SET['sources']]
            w.writerow([t,n,lang(t),any(r['match']=='exact' for r in rs),bool(pref),'; '.join(f"{r['site']}:{r['site_id']}:{r['lang']}:{r['match']}" for r in rs)])
    with (dest/'sources.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(['source','lang','kind','rows'])
        for k,v in sorted(inv.items()):
            if k[2]!='rows' or any(a==k[0] and b==k[1] and c!='rows' for a,b,c in inv): w.writerow([*k,v])
    for lc in ('sk','cs'):
        ts=[t for t in ids if lang(t)==lc]
        print(lc,len(ts),'exact',sum(any(r['match']=='exact' for r in candidates[t]) for t in ts),'preferred',sum(any(r['lang']==lc and r['site'] in SET['sources'] for r in candidates[t]) for t in ts))
    return candidates
def ts(s):
    try: return datetime.strptime(s.strip(),'%Y%m%d%H%M%S %z').astimezone(timezone.utc)
    except (ValueError,AttributeError): return None
def wrong(text,preferred):
    # Conservative signals, NOT a language classifier. Ignore short titles.
    if len(text)<40:return False
    sk=len(re.findall(r'\b(?:ktorý|ktorá|ktoré|ktorých|niektoré|ďalšie|ďalší|počas|môže|sú|niekoľko|príbeh|všetky|účinkujú)\b',text.lower()))
    cs=len(re.findall(r'\b(?:který|která|které|kterých|některé|další|během|může|jsou|několik|příběh|všechny|účinkují)\b',text.lower()))
    return (cs>=2 and sk==0) if preferred=='sk' else (sk>=2 and cs==0)
def merge(ids, sources, target, now=None):
    now=now or datetime.now(timezone.utc)
    end=now+timedelta(days=SET['days'])
    picked=defaultdict(list); report=defaultdict(Counter)
    for site,lc,file in sources:
        if not file.exists(): continue
        for p in ET.parse(file).getroot().findall('programme'):
            t=p.get('channel'); a,b=ts(p.get('start')),ts(p.get('stop'))
            if t not in ids or not a or not b or b<=a or b<=now or a>=end or not p.findtext('title'): continue
            if lc!=lang(t) and not SET['allow_other_language']: continue
            # Remove strongly mismatched descriptions rather than falsely label them.
            for d in list(p.findall('desc')):
                if wrong(d.text or '',lang(t)):
                    p.remove(d);report[t]['removed_suspect_desc']+=1
            if wrong(p.findtext('title') or '',lang(t)): continue
            # One selected title/description language where multiple elements exist.
            for tag in ('title','sub-title','desc'):
                els=p.findall(tag)
                if len(els)>1:
                    best=next((x for x in els if x.get('lang')==lang(t)),els[0])
                    for x in els:
                        if x is not best:p.remove(x)
            picked[t].append((lc!=lang(t),SET['sources'].index(site),a,b,p,site,lc))
    root=ET.Element('tv',{'generator-info-name':'SK-CZ EPG'})
    all_programs=[]
    for t, rows in sorted(picked.items()):
        accepted=[]
        for r in sorted(rows,key=lambda x:(x[0],x[1],x[2],x[3])):
            _,_,a,b,p,site,lc=r
            if any(a<e and b>s for s,e in accepted):
                report[t]['discarded_overlap']+=1;continue
            accepted.append((a,b));all_programs.append((t,a,p));report[t][f'{site}/{lc}']+=1
            if p.findtext('desc'):report[t]['with_description']+=1
        if accepted:
            ET.SubElement(ET.SubElement(root,'channel',id=t),'display-name').text=ids[t]
            report[t]['hours']=round(sum((min(e,end)-max(s,now)).total_seconds() for s,e in accepted)/3600,1)
    for _,_,p in sorted(all_programs,key=lambda x:(x[0],x[1])):root.append(p)
    target.mkdir(parents=True,exist_ok=True)
    data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    (target/'guide.xml').write_bytes(data)
    (target/'guide.xml.gz').write_bytes(gzip.compress(data,mtime=0))
    stats={'generated_utc':now.isoformat(),'requested_ids':len(ids),'covered_ids':len(picked),'programmes':len(all_programs),'channels':{t:dict(report[t]) for t in ids}}
    (target/'status.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
    print('Coverage:',stats['covered_ids'],'/',len(ids),'programmes:',len(all_programs))
    return stats
def main():
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['plan','build']);ap.add_argument('--upstream',type=Path,required=True);ap.add_argument('--playlist',type=Path);ap.add_argument('--output',type=Path,default=ROOT/'output');ap.add_argument('--public',action='store_true');args=ap.parse_args()
    up=args.upstream.resolve(); dest=args.output.resolve();dest.mkdir(parents=True,exist_ok=True)
    pl=args.playlist or dest/'input.m3u'
    if not args.playlist:
        with urlopen(SET['playlist'],timeout=60) as r:pl.write_bytes(r.read())
    ids=playlist(pl); candidates=plan(up,ids,dest)
    if args.mode=='plan':return
    approved=set(SET['approved_sources'])
    if args.public: approved &= set(SET['public_approved_sources'])
    if not approved:sys.exit('No approved sources. Review rights and config/settings.json.')
    batches=defaultdict(dict)
    for t,rs in candidates.items():
        for r in rs:
            site,lc=r['site'],r['lang']
            if site not in approved or site not in SET['sources'] or (lc!=lang(t) and not SET['allow_other_language']):continue
            batches[(site,lc)].setdefault(t,r)
    data_dir=dest/'raw';data_dir.mkdir(exist_ok=True)
    sources=[]
    for (site,lc),rs in batches.items():
        root=ET.Element('channels')
        for t,r in rs.items():
            c=ET.SubElement(root,'channel',{k:r[k] for k in ('site','site_id','lang','xmltv_id')});c.text=r['name']
        cfg=data_dir/f'{site}-{lc}.channels.xml'; ET.ElementTree(root).write(cfg,encoding='utf-8',xml_declaration=True)
        guide=data_dir/f'{site}-{lc}.xml';guide.unlink(missing_ok=True)
        cmd=['npm.cmd' if os.name=='nt' else 'npm','run','grab','--','--channels='+str(cfg),'--days='+str(SET['days']),'--maxConnections=1','--delay=1000','--timeout=30000','--output='+str(guide)]
        try:
            subprocess.run(cmd,cwd=up,check=True,timeout=2400)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:
            print('Source failed:',site,lc,e,file=sys.stderr);continue
        sources.append((site,lc,guide))
    stage=dest/'staging'
    stats=merge(ids,sources,stage)
    if not stats['programmes'] or stats['covered_ids']/len(ids)<SET['min_coverage']:
        sys.exit('Coverage below threshold. Do not deploy.')
    pub=dest/'public'; pub.mkdir(exist_ok=True)
    for name in ('guide.xml','guide.xml.gz','status.json'):
        os.replace(stage/name,pub/name)
if __name__=='__main__':main()
