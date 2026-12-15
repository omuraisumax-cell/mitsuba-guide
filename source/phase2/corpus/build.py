import hashlib,json,re,time,urllib.request,urllib.robotparser,urllib.error
from pathlib import Path
from io import BytesIO
from html.parser import HTMLParser
from datetime import datetime,timezone
import pypdfium2
import pdfplumber
ROOT=Path(__file__).resolve().parent
BASE='https://www.nta.go.jp'
UA='MitsubaOfficialEvidenceResearch/1.0'
ITEMS=[
('r6-guide',2024,'filing_guide','/taxes/shiraberu/shinkoku/tebiki/2024/pdf/001.pdf','令和6年分 所得税及び復興特別所得税の確定申告の手引き',None,None),
('r7-guide',2025,'filing_guide','/taxes/shiraberu/shinkoku/tebiki/2025/pdf/001.pdf','令和7年分 所得税及び復興特別所得税の確定申告の手引き',None,None),
('r8-guide-target',2026,'filing_guide','/taxes/shiraberu/shinkoku/tebiki/2026/pdf/001.pdf','令和8年分 所得税及び復興特別所得税の確定申告の手引き',None,None),
('r7-reform-qa',2025,'reform_qa','/publication/pamph/gensen/0025005-051.pdf','令和7年度税制改正（基礎控除の見直し等関係）Q&A','2025-12-01',None),
('r8-reform-qa',2026,'reform_qa','/users/gensen/2026kiso/pdf/0026005-024.pdf','令和8年度税制改正（所得税の基礎控除の引上げ等関係）Q&A','2026-12-01',None),
('r7-reform-html',2025,'reform_summary','/users/gensen/2025kiso/index.htm','令和7年度税制改正による所得税の基礎控除の見直し等','2025-12-01',None),
('r8-reform-html',2026,'reform_summary','/users/gensen/2026kiso/index.htm','令和8年度税制改正による所得税の基礎控除の引上げ等','2026-12-01',None),
('r8-employee',2026,'year_end_withholding','/users/gensen/nencho/index/kyuyosyotokusya.htm','給与所得者（従業員）の方へ（令和8年分）',None,None),
('r8-nencho',2026,'year_end_withholding','/users/gensen/nencho/index/shikata.htm','令和8年分年末調整のしかた（手順などの説明）',None,None),
]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
last=0
def fetch(path):
    global last
    allowed={'/robots.txt','/chuijiko/copy.htm'}|{i[3] for i in ITEMS}
    if path not in allowed:raise ValueError('not allowlisted')
    time.sleep(max(0,last+1.25-time.monotonic()));last=time.monotonic()
    with opener.open(urllib.request.Request(BASE+path,headers={'User-Agent':UA}),timeout=20) as r:
        c=r.read(35_000_001)
        if len(c)>35_000_000:raise ValueError('body size cap')
        return c
class HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.depth=0;self.parts=[];self.live=0;self.chunks=[];self.heading='';self.h=False;self.cell=None;self.tables=[];self.skip=0
    def flush(self):
        body='\n'.join(' '.join(x.split()) for x in ''.join(self.parts).splitlines() if x.strip())
        if body:self.chunks.append({'heading':self.heading,'text':body,'page':None})
        self.parts=[]
    def handle_starttag(self,t,aa):
        a=dict(aa)
        if t in {'script','style','template','nav','footer'}:self.skip+=1
        if self.skip:return
        if a.get('id') in {'contents','main','content'} and not self.live:self.live=1
        elif t=='div' and self.live:self.live+=1
        if not self.live:return
        if t in ('h1','h2','h3'):self.flush();self.heading='';self.h=True
        if t in {'li','div','br','p','tr','dt','dd','td','th'}:self.parts.append('\n')
        if t=='table':self.tables.append({'heading':self.heading,'rows':[]})
        if t=='tr' and self.tables:self.tables[-1]['rows'].append([])
        if t in ('td','th') and self.tables and self.tables[-1]['rows']:
            self.cell={'text':'','kind':t,'rowspan':a.get('rowspan','1'),'colspan':a.get('colspan','1')}
            self.tables[-1]['rows'][-1].append(self.cell)
    def handle_endtag(self,t):
        if t in {'script','style','template','nav','footer'} and self.skip:self.skip-=1;return
        if self.skip or not self.live:return
        if t in ('h1','h2','h3'):self.h=False
        if t in {'li','div','br','p','tr','dt','dd'}:self.parts.append('\n')
        if t in {'td','th'}:self.cell=None
        if t=='div':self.live-=1
    def handle_data(self,s):
        if self.skip or not self.live:return
        if self.h:self.heading+=s.strip()
        else:self.parts.append(s)
        if self.cell is not None:self.cell['text']+=s
def html(c):
    m=re.search(rb'charset\s*=\s*["\']?\s*([\w-]+)',c[:4096],re.I)
    enc=(m[1].decode().lower() if m else 'utf-8')
    if enc in ('shift_jis','shift-jis'):enc='cp932'
    return c.decode(enc)
def main():
    robots=urllib.robotparser.RobotFileParser()
    robots.parse(fetch('/robots.txt').decode('utf8').splitlines())
    if not robots.can_fetch(UA,BASE+'/chuijiko/copy.htm'):raise RuntimeError('terms disallowed')
    terms=html(fetch('/chuijiko/copy.htm'))
    if '公共データ利用規約' not in terms:raise RuntimeError('terms changed')
    output=[]; errors=[]
    phase1=ROOT.parents[2]/'ponkun-tax-answer'/'collector'/'data'/'pages.json'
    if phase1.exists():
        arr=json.loads(phase1.read_text(encoding='utf-8'))
        jsondump('phase1_reference.json',{'read_only':str(phase1),'page_count':len(arr),'code_provenance':[{k:r.get(k) for k in ('code','url','law_as_of','sha256')} for r in arr if r.get('code') in {'1199','1410','1180','1191','1195','1120','1900'}],'policy':'Phase 1 records are cross references, not evidence of applicability to requested years.'})
    (ROOT/'raw').mkdir(exist_ok=True)
    for ident,year,typ,path,title,effective,asof in ITEMS:
        try:
            if not robots.can_fetch(UA,BASE+path):raise ValueError('robots denied')
            p=ROOT/'raw'/(ident+Path(path).suffix)
            if p.exists():c=p.read_bytes()
            else:c=fetch(path);p.write_bytes(c)
            tables=[]
            if path.endswith('.pdf'):
                if not c.startswith(b'%PDF-'):raise ValueError('not PDF')
                reader=pypdfium2.PdfDocument(c)
                first=reader[0].get_textpage().get_text_range() or ''
                norm=re.sub(r'\s+','',first).translate(str.maketrans('６７８','678'))
                marker='令和'+str(year-2018)+('年分' if typ=='filing_guide' else '年')
                if marker not in norm and not (ident=='r6-guide' and '年分6令和' in norm):raise ValueError('year not in PDF first page')
                sections=[]
                for ix,page in enumerate(reader,1):
                    v=page.get_textpage().get_text_range() or ''
                    if v.strip():sections.append({'heading':title,'text':v,'page':ix})
                with pdfplumber.open(BytesIO(c)) as doc:
                    for ix,pdfpage in enumerate(doc.pages,1):
                        if typ=='filing_guide':continue
                        if ix not in (3,4,5,6,7):continue
                        try:
                            for table in pdfpage.find_tables():
                                tables.append({'page':ix,'bbox':table.bbox,'rows':table.extract(),'status':'raw_geometry_needs_row_header_and_footnote_verification'})
                        except (TypeError,ValueError) as e:
                            errors.append({'id':ident,'page':ix,'error':'table_geometry_'+type(e).__name__})
            else:
                tree=HTML();tree.feed(html(c));tree.flush()
                sections=tree.chunks;tables=tree.tables
                if not sections or not re.search(r'令和\s*[７８78]\s*年', ''.join(x['heading']+x['text'] for x in sections)):raise ValueError('year or HTML main missing')
            topics=['1199','1410','1180','1191','1195','1177'] if year != 2024 else ['1199','1410','1180','1191','1195'];
            if typ=='filing_guide':topics += ['1120','2260','1900'];
            output.append(dict(id=ident,related_codes=topics,tax_year=year,source_type=typ,url=BASE+path,title=title,law_as_of=asof,effective_from=effective,scope='所得税の確定申告' if typ=='filing_guide' else '所得税・源泉所得税／年末調整',sections=sections,tables=tables,limitations=['適用年分・施行日・資料基準日は別。施行日は改正全条項や手続に一律適用しない。','表抽出行の交差・結合セル・脚注を原本照合しない限り、単独で金額根拠にしない。'],sha256=hashlib.sha256(c).hexdigest()))
            jsondump('official_year_sources.json',output)
            print(ident,len(sections),len(tables),flush=True)
        except urllib.error.HTTPError as e:
            errors.append({'id':ident,'url':BASE+path,'http_status':e.code})
            if e.code in (401,403,429,503):break
        except (ValueError,TypeError,OSError) as e:errors.append({'id':ident,'url':BASE+path,'error':str(e)})
    jsondump('collection_status.json',{'count':len(output),'planned':len(ITEMS),'errors':errors,'terms':'https://www.nta.go.jp/chuijiko/copy.htm','robots':'https://www.nta.go.jp/robots.txt','checked_at':datetime.now(timezone.utc).isoformat()})
def jsondump(name,d):
    p=ROOT/(name+'.tmp');p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf8');p.replace(ROOT/name)
if __name__=='__main__':main()
