"""Adaptive Device Radar: clinical relevance filtering, first-seen tracking, HTML dashboard and email."""
import os, json, datetime, urllib.request, urllib.parse, pathlib, re, html, smtplib
from email.message import EmailMessage
ROOT = pathlib.Path(__file__).resolve().parent
NOW = datetime.datetime.now(datetime.timezone.utc)
LOOKBACK = max(1, min(30, int(os.getenv('LOOKBACK_DAYS', '7'))))
CUTOFF = (NOW - datetime.timedelta(days=LOOKBACK)).strftime('%Y-%m-%d')
# These are functional searches, not a generic 'adaptive' keyword search.
CATEGORIES = {
 'Upper extremity & hand function': {'terms':['adaptive utensil','built up grip','universal cuff','one handed aid','writing grip','hand splint'], 'signals':['utensil','spoon','fork','grip','cuff','hand','writing','pen','pencil','splint','finger','jar opener','bottle opener']},
 'Daily living & self-care': {'terms':['dressing aid','button hook','zipper pull','toothbrush holder','feeding aid','page turner'], 'signals':['dressing','button','zipper','toothbrush','feeding','grooming','page turner','soap','comb','shoe','sock','hygiene']},
 'Wheelchair & mobility': {'terms':['wheelchair accessory','wheelchair joystick','walker attachment','cane holder'], 'signals':['wheelchair','joystick','walker','cane','mobility','crutch','rollator','wheelchair mount']},
 'Communication & access': {'terms':['adaptive switch','assistive switch','aac device','communication aid','tablet mount disability'], 'signals':['switch','aac','communication','tablet mount','keyguard','keyboard','accessibility','assistive input','head pointer']},
 'Pediatric & play': {'terms':['adaptive toy','accessible toy','toy switch','pediatric therapy','adaptive gaming'], 'signals':['toy','play','pediatric','child','gaming','game controller','switch toy','sensory']},
}
FUNCTIONAL = ['assistive','adaptive','disability','accessible','occupational therapy','rehabilitation','limited dexterity','one handed','one-handed','weak grip','hand function','independence','functional','wheelchair','mobility','therapeutic','therapy','special needs','accessibility','amputee','prosthetic']
EXCLUDE = ['miniature figurine','cosplay helmet','decorative vase','wall art','keychain collection','tabletop miniature','fan art','figurine']
items=[]; status=[]
def get_json(url,headers=None,payload=None):
    data=json.dumps(payload).encode() if payload is not None else None
    req=urllib.request.Request(url,data=data,headers={'User-Agent':'AT-Device-Radar/2.0','Accept':'application/json',**(headers or {})})
    with urllib.request.urlopen(req,timeout=25) as r:return json.load(r)
def classify(title,description,tags='',search_category=''):
    text=' '.join(map(str,[title or '',description or '',tags or ''])).lower()
    if any(word in text for word in EXCLUDE):return None
    scored=[]
    for category,config in CATEGORIES.items():
        hits=[w for w in config['signals'] if w in text]
        if hits:scored.append((len(hits),category,hits))
    if not scored:return None
    scored.sort(reverse=True)
    count,category,hits=scored[0]
    functional=any(w in text for w in FUNCTIONAL)
    # Require clinical/function intent OR multiple concrete device signals.
    if not functional and count<2:return None
    score=min(100,35+min(count,4)*12+(20 if functional else 0)+(8 if search_category==category else 0))
    return category,score,'Matched '+', '.join(hits[:4])+(' and functional/accessibility context' if functional else '')
def add(source,title,url,date,description='',author='',license='',search_category='',tags='',image=''):
    if not title or not url or not str(url).startswith('https://'):return
    desc=re.sub('<[^>]+>',' ',str(description or ''))[:700]
    result=classify(title,desc,tags,search_category)
    if not result:return
    category,score,reason=result
    items.append(dict(source=source,title=str(title),url=str(url).split('?')[0],date=str(date or ''),description=desc,author=str(author or ''),license=str(license or ''),category=category,score=score,why=reason,image=str(image or '')))
def github():
    count=0
    # GitHub is project discovery; pushed_at means updated, not newly published.
    for category,config in CATEGORIES.items():
        for term in config['terms']:
            try:
                q=f'{term} 3d print pushed:>={CUTOFF}'
                headers={'Authorization':'Bearer '+os.environ['GITHUB_TOKEN']} if os.getenv('GITHUB_TOKEN') else {}
                data=get_json('https://api.github.com/search/repositories?'+urllib.parse.urlencode({'q':q,'sort':'updated','order':'desc','per_page':10}),headers)
                for row in data.get('items',[]):
                    add('GitHub project',row.get('name') or row.get('full_name'),row.get('html_url'),row.get('pushed_at'),row.get('description'),row.get('owner',{}).get('login'),(row.get('license') or {}).get('spdx_id',''),category)
                    count+=1
            except Exception as e:status.append(f'GitHub {term}: {str(e)[:100]}')
    status.append(f'GitHub checked {count} project leads; updates are not model publication dates.')
def fetchlayer(source,endpoint,sortfield,sortvalue):
    key=os.getenv('FETCHLAYER_API_KEY')
    if not key:
        status.append(f'{source}: optional FetchLayer key not configured.')
        return
    count=0
    for category,config in CATEGORIES.items():
        for term in config['terms']:
            try:
                payload={'query':term,sortfield:sortvalue,'limit':20}
                if source=='Printables':payload['price']='free'
                else:payload['printableOnly']=True
                data=get_json('https://api.fetchlayer.dev/'+endpoint+'/search-models',{'Authorization':'Bearer '+key,'Content-Type':'application/json'},payload)
                for row in data.get('models',[]):
                    date=row.get('firstPublishedAt') or row.get('publishedAt') or row.get('createdAt') or ''
                    if date and str(date)[:10]<CUTOFF:continue
                    designer=row.get('designer') or row.get('creator') or {}
                    if not isinstance(designer,dict):designer={}
                    tags=row.get('tags') or []
                    tags=' '.join(map(str,tags)) if isinstance(tags,list) else str(tags)
                    image=row.get('thumbnailUrl') or row.get('imageUrl') or ''
                    add(source,row.get('name') or row.get('title'),row.get('url'),date,row.get('description'),designer.get('displayName') or designer.get('name'),row.get('license'),category,tags,image)
                    count+=1
                for note in data.get('notes',[])[:2]:status.append(f'{source}: {str(note)[:140]}')
            except Exception as e:status.append(f'{source} {term}: {str(e)[:100]}')
    status.append(f'{source} checked {count} model candidates before relevance filtering.')
def send_email(report):
    if not (os.getenv('SMTP_HOST') and os.getenv('REPORT_TO')):
        status.append('Email not sent: configure SMTP_HOST and REPORT_TO plus SMTP credentials.')
        return
    msg=EmailMessage();msg['Subject']=f"Adaptive Device Radar: {report['new_count']} newly discovered candidates | {NOW.date()}"
    msg['From']=os.getenv('SMTP_FROM') or os.getenv('SMTP_USER','');msg['To']=os.environ['REPORT_TO']
    candidates=[x for x in report['items'] if x['new']][:30]
    plain=[f"Daily adaptive device discovery: {len(candidates)} new candidates",'New means first observed by this scanner, not necessarily newly published.','']
    for x in candidates:plain.extend([f"{x['category']} | {x['title']} ({x['score']}/100)",x['url'],''])
    msg.set_content('\n'.join(plain))
    cards=''.join(f'<tr><td style="padding:16px;border-bottom:1px solid #dde7eb"><div style="font-size:12px;color:#116c67">{html.escape(x["category"])} · relevance {x["score"]}/100</div><strong>{html.escape(x["title"])}</strong><p style="color:#526471">{html.escape(x["description"][:180])}</p><a href="{html.escape(x["url"],quote=True)}">View model or project →</a></td></tr>' for x in candidates)
    msg.add_alternative(f'<div style="font-family:Arial,sans-serif;max-width:660px;margin:auto"><h1 style="color:#145b65">Adaptive Device Radar</h1><p><strong>{report["new_count"]} new candidates</strong> in today’s discovery report.</p><p>Filtered for hand function, ADLs, mobility, communication and pediatric play. These are unreviewed ideas, not clinically validated devices.</p><table style="width:100%;border-collapse:collapse">{cards or "<tr><td>No newly discovered candidates today.</td></tr>"}</table><p style="font-size:12px;color:#64748b">New = first seen by scanner. Confirm publication date, model files, licenses and clinical safety.</p></div>',subtype='html')
    with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=30) as smtp:
        smtp.starttls();smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);smtp.send_message(msg)
    status.append('Daily email sent.')
def main():
    github();fetchlayer('Printables','printables','sort','latest');fetchlayer('MakerWorld','makerworld','sortBy','newest')
    best={}
    for x in items:
        if x['url'] not in best or x['score']>best[x['url']]['score']:best[x['url']]=x
    path=ROOT/'seen.json'
    try:seen=json.loads(path.read_text()) if path.exists() else {}
    except (ValueError,OSError):seen={}
    first_run=not path.exists()
    results=list(best.values())
    for x in results:
        x['new']=x['url'] not in seen
        seen.setdefault(x['url'],NOW.isoformat())
    results.sort(key=lambda x:(x['new'],x['score'],x['date']),reverse=True)
    path.write_text(json.dumps(seen,indent=2),encoding='utf-8')
    report={'generated':NOW.isoformat(),'lookback_days':LOOKBACK,'count':len(results),'new_count':sum(x['new'] for x in results),'baseline':first_run,'status':status,'items':results}
    (ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    template=(ROOT/'dashboard.html').read_text(encoding='utf-8')
    safe=json.dumps(report,ensure_ascii=False).replace('</','<\\/')
    (ROOT/'report.html').write_text(template.replace('/*__EMBEDDED_REPORT__*/','window.EMBEDDED_REPORT='+safe+';'),encoding='utf-8')
    try:send_email(report)
    except Exception as e:status.append('Email delivery failed: '+str(e)[:150])
    # Rewrite report status if email failed/succeeded.
    (ROOT/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    (ROOT/'report.html').write_text(template.replace('/*__EMBEDDED_REPORT__*/','window.EMBEDDED_REPORT='+json.dumps(report,ensure_ascii=False).replace('</','<\\/')+';'),encoding='utf-8')
    print(f"{len(results)} relevant candidates, {report['new_count']} first-seen")
if __name__=='__main__':main()
