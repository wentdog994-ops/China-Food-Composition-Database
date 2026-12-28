#!/usr/bin/env python3
"""Build static files and validate every field. Python >= 3.10, standard library only."""
from pathlib import Path
from collections import defaultdict, Counter
from html import escape as esc
from urllib.parse import quote,unquote
import sqlite3,json,hashlib,os,re,shutil,tempfile,unicodedata
from decimal import Decimal

root=Path(__file__).resolve().parent
if root.name=='scripts': root=root.parent
os.chdir(root)
REPO="wentdog994-ops/China-Food-Composition-Database"
RAW=f"https://raw.githubusercontent.com/{REPO}/main/"
WEB="https://wentdog994-ops.github.io/China-Food-Composition-Database/"
GH=f"https://github.com/{REPO}/blob/main/"
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
before=digest('food.sqlite3')
db=sqlite3.connect(Path('food.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
def Q(s):return db.execute(s)
def check(ok,*why):
 if not ok:raise ValueError(why)
check(Q('pragma integrity_check').fetchone()[0]=='ok' and not Q('pragma foreign_key_check').fetchone(),'sqlite')
langs=json.loads(Path('languages.json').read_text(encoding='utf8'))
temp=tempfile.TemporaryDirectory(dir=root);work=Path(temp.name)
paths=set();linkset=set()
def dump(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def write(p,s):
 check(p not in paths and '..' not in p.split('/'),p)
 paths.add(p);x=work/p;x.parent.mkdir(exist_ok=True,parents=True);x.write_bytes((s.rstrip('\n')+'\n').encode())
def link(p,base=RAW):
 linkset.add(p);return base+quote(p,safe='/.-_')
def fmt(t):return str(t or '').strip().replace('\n',' ').replace('\r',' ')
def items(seq):return list(dict.fromkeys(t for t in seq if t))
def split(t):return items(fmt(a)for a in re.split('[、，;；]',t or ''))
def base(t):return re.split('[（(［\\[]',t)[0].strip()
def anchor(p,label):return '<a href="'+esc(link(p,WEB))+'">'+esc(label)+'</a>'
def html(title,body):
 return """<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>"""+esc(title)+""" · 食物营养查询</title><style>
*{box-sizing:border-box}body{background:#f6f8f5;color:#152f2a;font:1.03rem/1.7 system-ui,sans-serif;margin:0}main{max-width:62rem;margin:auto;padding:2rem 1rem 5rem}nav,small{font-size:.92rem;color:#456258}nav{display:flex;gap:1rem;flex-wrap:wrap;border-bottom:1px solid #cbdbd4;padding-bottom:1rem}h1{font-size:clamp(1.6rem,4vw,2.45rem);line-height:1.3}h2{font-size:1.2rem;margin:1.6em 0 .5em}a{color:#006953;text-underline-offset:.18em}a:hover{color:#a6471a}pre{white-space:pre-wrap;font:inherit;font-variant-numeric:tabular-nums;background:white;padding:1rem;border:1px solid #d8e3de;border-radius:10px}p,pre,li{overflow-wrap:anywhere}ul{padding:0;list-style:none}li{background:white;padding:.7em .9em;border-bottom:1px solid #dae3de}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(13rem,1fr));gap:.4rem}summary{cursor:pointer}small{display:block}</style><main><nav>"""+' '.join([anchor('index.html','营养查询'),anchor('categories/index.html','分类目录'),anchor('names.html','名称索引'),anchor('index.txt','TXT 索引'),anchor('index.json','JSON 索引')])+'</nav><h1>'+esc(title)+'</h1>'+body+'</main></html>'
def line(n):
 value=n['symbol'] or ''
 if n['value'] is not None:value=format(n['value'],'.'+str(n['decimals'])+'f')+value
 info=[n['unit'] or '无量纲',n['basis']]
 if n['denominator']:info.append('分母 '+n['denominator'])
 if n['status'] and n['status']!='*':info.append(n['status'])
 return fmt(n['name'])+' ['+n['key']+']　'+value+'　'+' ｜ '.join(info)
def textfood(d):
 fields={'id':'查询编号','food_code':'食物编码','food_id':'食材ID','name':'名称','original_name':'原名','category':'分类','english':'英文名','aliases':'别名','latin':'拉丁学名',}
 ls=[]
 for k,l in fields.items():
  x=d.get(k)
  if x:ls.append(l+'　'+('、'.join(x) if isinstance(x,list)else fmt(x)))
 if not d['samples']:ls.append('仅名称索引，无独立营养数值。')
 for row in d['samples']:
  ls+=['','【'+row['series']+'】 '+row['sample_id']]
  for k,l in [('food_name','样品名'),('table_serial','表序'),('aliases','别名'),('english','英文名'),('latin','拉丁学名'),('category','分类'),('variety','品种'),('state','状态'),('origin','产地'),('process','处理'),('description','样品描述')]:
   if row.get(k):ls.append(l+'　'+fmt(row[k]))
  ls.extend(line(n)for n in row['nutrients'])
  for n in row['nutrients']:
   source=n.get('representative_source')
   if source:ls.append(n['name']+'来源　'+source['name']+' · '+source['sample_id']+'（表序 '+source['serial']+'）')

 return '\n'.join(ls)+'\n'
F={r['food_id']:dict(r)for r in Q('select *from foods order by food_id')}
N=defaultdict(set)
for f,n in Q('select * from names order by 1,2'):N[f].add(n)
D={};B=defaultdict(list)
def entry(k,f,c,name):
 check(k not in D and re.fullmatch('[a-zA-Z0-9_-]+',k),k)
 D[k]=dict(id=k,food_id=f,food_code=c,name=name,category=F[f]['category'],english=None,aliases=[],latin=None,samples=[])
 B[f].append(k)
for c,f,n in Q('select *from codes order by 1'):entry(c,f,c,n)
sample={}
for row in Q("select *from samples order by case series when '样品描述' then 0 when '常规营养' then 1 when '氨基酸' then 2 when '脂肪酸' then 3 else 4 end, sample_id"):
 a=dict(row);sid=a['sample_id'];c=a['food_code'];f=a['food_id'];k=c or sid
 if not c:entry(k,f,None,a['food_name'])
 check(D[k]['food_id']==f and sid not in sample,sid)
 a['nutrients']=[];D[k]['samples'].append(a);sample[sid]=a
for f in F:
 if not B[f]:entry(f,f,None,F[f]['name'])
symbols={'微量或未检出':'Tr','未检测':'—','未检出':'Tr','空白':'','短横线':'-','无可用值':'un','*':'*'}
# 补充项保留原专项表样品和来源，禁止与原项重复累加。
linked={}
if Q("select name from sqlite_master where type='table' and name='representative_links'").fetchone():
 for a in Q('''select l.sample_id,n.field_key,l.source_sample_id,b.food_name,b.table_serial,
 t.value as actual,m.value as source_value,t.status as actual_status,m.status as source_status
 from representative_links l join nutrients n on n.id=l.nutrient_id
 join samples b on b.sample_id=l.source_sample_id
 join measurements t on t.sample_id=l.sample_id and t.nutrient_id=l.nutrient_id
 join measurements m on m.sample_id=l.source_sample_id and m.nutrient_id=l.nutrient_id'''):
  check(a['actual']==a['source_value'] and a['actual_status']==a['source_status'],'source mismatch')
  linked[a['sample_id'],a['field_key']]=dict(sample_id=a['source_sample_id'],name=a['food_name'],serial=a['table_serial'])
integrated={}
for t,k,s in Q('select l.sample_id,n.field_key,l.source_sample_id from integrated_links l join nutrients n on n.id=l.nutrient_id'):
 integrated[t,k]=s
complete={sample[t]['food_code'] or t for t,k in integrated}
def nutrient(r):
 sid,k,label,v,prec,u,b,den,st=r
 n=dict(key=k,name=label,value=v,unit=u,decimals=prec,basis=b,denominator=den,status=st,symbol=symbols.get(st))
 if (sid,k)in linked:n['representative_source']=linked[sid,k]
 if (sid,k) in integrated:n['source_sample_id']=integrated[sid,k]
 return n
sql='select sample_id,field_key,field_name,value,decimals,unit,basis,denominator,status from food_search order by sample_id,field_key'
count=0
for row in Q(sql):
 n=nutrient(row);sample[row[0]]['nutrients'].append(n);count+=1
 check(n['status']!='参考' and (n['value'] is not None or n['symbol'] is not None),row[0])
manual={'082103':['牛后腿肉','牛后腿'],'091112':['鸡胸肉','鸡胸'],'081110':['瘦猪肉','猪瘦肉'],'072017':['黑芝麻'],'072016':['白芝麻'],'045217':['西蓝花','青花菜']}
groups=defaultdict(list);byname=defaultdict(set);summary={};seen=set();verified=0
def category(t):
 return (t or '其他').split('/')[0].strip()
def rowlinks(k):
 return {'txt':link('text/'+k+'.txt'),'json':link('foods/'+k+'.json'),'web':link('view/'+k+'.html',WEB)}
# 只取同一编码的样品描述。区分购入状态和制样，保留未删节的原名及描述。
descriptors=set("""生 熟 鲜 鲜肉 鲜活 新鲜 冷冻 冷藏 冰鲜 真空冷冻运输 冷冻运输 无皮无骨 无骨 无皮 去皮 去骨 带皮 带骨 不含鱼骨和内脏 去大骨 去刺 去鳞 去鳃 去鳍 去壳 去硬壳 带壳 去内脏 去头 去筋 去爪 去蒂 去核 去子 去根 去瓤 去叶 去老叶 去粗根 去根须 去果芯 去老茎 去粗茎 去节 去表皮刺 去除头和爪 瘦 纯瘦肉 肥瘦肉 肥瘦 后腿肉 牛腱肉 牛霖肉 藏香猪后腿 整只 干 干品 干燥 晒干 晾干 阴干 风干 油浸 腌制 发酵 加盐 加盐风干 罐装 超高温灭菌 人工养殖 野生 深海 水池养 隔水蒸 隔水蒸15分钟 泡发 烤熟 蒸熟 煮熟 裹面包屑冷冻""".split())
expansion={'整块带骨带皮肉':['带骨','带皮'],'带皮带骨':['带皮','带骨'],'含鱼皮':['带皮'],'骨和内脏':['去骨','去内脏'],'胸脯肉皮肉混合打匀':['胸脯肉','皮肉混合'],'鲜活鱼去鳞':['鲜活','去鳞'],'鱼化冻后去鳞':['化冻','去鳞'],'除去内脏':['去内脏']}
def display(d):
 name=d['name'];ss=d['samples']
 sample_rows=[z for z in ss if z['series']=='样品描述']
 check(len(sample_rows)<=1,d['id'])
 if not sample_rows:return name,[]
 row=sample_rows[0]; check(row['food_code']==d['food_code'] and row['food_id']==d['food_id'],d['id'])
 desc=re.split('主要原料|配料|商品名|原料：',row['description'] or '')[0]
 def parts(text):
  return items(v for p in re.split('[，。、；,;]',text or '') for v in expansion.get(p.strip(),[p.strip()] if p.strip() in descriptors else []))
 tags=parts(desc); prep=parts(row['process'])
 # 食用部已去除的部分不使用原料状态描述。
 for tag in prep:
  if tag in ['去壳','去硬壳','去骨','去皮','去刺']:
   tags=[v for v in tags if v!='带'+tag[-1] and not(v=='带壳' and tag=='去皮')]
 if '泡发' in prep:tags=[t for t in tags if t!='干']
 # 运输温度不等同于食用状态；重复的运输说明仅保留在描述中。
 tags=[t for t in tags if t not in ('冷冻运输','真空冷冻运输')]
 existing=re.split('[（），,、；()]+',name)
 if any(t in existing for t in ('干','干制','干品')):tags=[t for t in tags if t not in ('鲜','鲜活','新鲜')]
 if '带壳' in existing and '去壳' in prep:prep=['制样去壳' if t=='去壳' else t for t in prep]
 tags=[('熟' if t in ('烤熟','蒸熟','煮熟') and t[0] in existing else t) for t in tags]
 labels=items(t for t in tags+prep if t not in existing and not (t=='去骨' and '脱骨' in name) and not (t in ('牛腱肉','牛霖肉') and t in name))
 if not labels:return name,[]
 head,br,tail=name.partition('[')
 if not br:head,br,tail=name.partition('［')
 note='、'.join(labels)
 shown=head[:-1]+'、'+note+'）' if head.endswith('）') else head+'（'+note+'）'
 return shown+br+tail,labels


def rank(k):
 d=D[k];return (not any(a['series']=='常规营养'for a in d['samples']),not bool(d['food_code']),not any(a['nutrients'] for a in d['samples']),k)
for k,d in D.items():
 f=d['food_id'];ss=d['samples']
 d['category']=next((r['category'] for r in ss if r['category']),d['category'])
 d['english']=langs['english'].get(k) or next((a['english'] for a in ss if a['english']),None)
 d['aliases']=items(n for a in ss for n in split(a['aliases']))
 scientific=items([a['latin']for a in ss]+[la for cn,la in langs['latin'].get(f,[]) if cn and base(cn)==base(d['name'])])
 d['latin']=' / '.join(scientific) or None
 terms=items([d['name'],base(d['name']),d['english'],*scientific,*d['aliases'],*manual.get(k,[]),*[a['food_name'] for a in ss]])
 
 old=d['name']
 shown,tags=display(d)
 if k in complete:
  shown+='（完整数据）'
  for a in ss:
   sources=items(n.get('source_sample_id') for n in a['nutrients'])
   for sid in sources:
    if sample[sid]['series'] not in a['series'].split('、'):a['series']+='、'+sample[sid]['series']
    terms.extend([sample[sid]['food_name'],sample[sid]['english']])
    check(all(any({x:y for x,y in n.items() if x!='source_sample_id'}==m for m in sample[sid]['nutrients']) for n in a['nutrients'] if n.get('source_sample_id')==sid),sid)
 if tags or k in complete:
  d['original_name']=old
  d['name']=shown
  terms=items([*terms,shown,shown.split('[')[0]])
 # 同时可用常见名称与取样特征检索；不向原名添加推测条件。
 if tags:
  for term in items([base(old),*manual.get(k,[]),*d['aliases']]):
   if term:terms.append(term+'（'+'、'.join(tags)+'）')
  terms=items(terms)
 if len(B[f])==1:terms=items(terms+sorted(N[f]))
 for t in terms:byname[t].add(k)
 for key in ('去皮','去骨','带皮','带骨','冷冻','冷藏','去刺','无皮','无骨','去壳','生','熟'):
  if key in tags or ('无皮无骨' in tags and key in ('去皮','去骨','无皮','无骨')):
   for nm in items([base(old),*manual.get(k,[])]):
    if nm:
     terms.append(key+nm)
     byname[key+nm].add(k)
 cat=category(d['category']);groups[cat].append(k)
 detail=items(z[a]for z in ss for a in ['variety','origin'] if z[a] and z[a] not in shown)
 for z in ss:
  if z['description'] and z['description'] not in terms:terms.append(z['description'])
  if z['process'] and z['process'] not in terms:terms.append(z['process'])

 terms=items(terms)
 related_series=[n['name']+'（代表值）' for a in ss for n in a['nutrients'] if 'representative_source' in n]
 label=' · '.join(items([d['name'],*d['aliases'],*manual.get(k,[]),*detail]))+' ｜ '+k+' ｜ '+'、'.join(items([a['series']for a in ss if a['nutrients']]+related_series) or ['仅目录'])
 summary[k]=dict(name=shown,original_name=old,id=k,food_id=f,category=cat,label=label,terms=terms,**rowlinks(k))
 write('foods/'+k+'.json',dump(d))
 txt=textfood(d);write('text/'+k+'.txt',txt)
 page=html(d['name']+' · '+k,'<p>'+anchor('text/'+k+'.txt','纯文本')+'　'+anchor('foods/'+k+'.json','JSON')+'</p><pre>'+esc(txt)+'</pre>')
 write('view/'+k+'.html',page)
 loaded=json.loads((work/('foods/'+k+'.json')).read_text(encoding='utf8'))
 check(loaded==d and (work/('text/'+k+'.txt')).read_text(encoding='utf8')==textfood(loaded),k)
 for a in loaded['samples']:
  sid=a['sample_id'];check(sid not in seen and (a['food_code']or sid)==k and a['food_id']==f,sid);seen.add(sid)
  for n in a['nutrients']:
   if n['value'] is not None:check(Decimal(format(n['value'],'.'+str(n['decimals'])+'f'))==Decimal(str(n['value'])),sid)
   verified+=1
check(set(sample)==seen and verified==count,'samples or fields')
check(len(D)==len(B.keys())+sum(len(v)-1 for v in B.values()) and set(B)==set(F),'foods')
check(set(k for k,d in D.items() if d['food_code'])=={r[0]for r in Q('select food_code from codes')},'codes')
def listitem(k,full=False):
 r=summary[k]
 return '<li>'+anchor('view/'+k+'.html',r['label'])+'　'+anchor('text/'+k+'.txt','TXT')+'　'+anchor('foods/'+k+'.json','JSON')+('<small>'+esc(' · '.join(r['terms']))+'</small>' if full else '')+'</li>'
def textitem(k):
 r=summary[k];return r['label']+'\n'+r['txt']+'\n'+r['json']+'\n'+r['web']
ordered=sorted(D,key=lambda k:(summary[k]['category'],rank(k)))
check(len(ordered)==sum(map(len,groups.values())),'index')
# 未明确对应某一编码的中英文与学名只作名称组检索，不当作特定样品的事实。
extra=defaultdict(set)
for f in F:
 for term in sorted(N[f]):
  if not byname[term].intersection(B[f]):extra[term].add(f)
for f,ll in langs['latin'].items():
 if f in B:
  for cn,la in ll:
   if la and not byname[la].intersection(B[f]):extra[la].add(f)
for t,fs in extra.items():
 for f in sorted(fs):
  for k in B[f]:
   if t not in summary[k]['terms']:summary[k]['terms'].append(t)
# 目录组名只扩大候选，不合并营养数据。
write('index.json',dump([summary[k]for k in ordered]))
write('index.txt','\n\n'.join(' / '.join([summary[k]['category']]+summary[k]['terms'])+'\n'+textitem(k) for k in ordered))
head='<p>使用浏览器的页内查找输入名称或编码。查看部位、处理状态、产地及表名后选择样品。</p>'
namehtml=[];indexed=set();namepaths={};short={}
for term in sorted(set(byname)|set(extra)):
 direct=sorted(byname[term],key=rank)
 related=sorted({k for f in extra[term] for k in B[f]}-set(direct),key=rank)
 if not direct and not related:continue
 indexed.update(direct+related)
 path='names/'+term+'.txt'
 safe=bool(re.fullmatch('[一-龥A-Za-z0-9（）()·、，_ -]{1,65}',term)) and not re.fullmatch('(?i:aux|con|prn|nul|com[0-9]|lpt[0-9])',term)
 if safe and path.lower() not in namepaths and term==term.strip():
  namepaths[path.lower()]=term
  write(path,term+'\n'+'\n'.join(textitem(k) for k in direct)+ ('\n同组候选，需核实样品\n'+'\n'.join(textitem(k)for k in related) if related else ''))
  short[term]=link(path)
 if related:namehtml.append('<li>'+esc(term)+' · 同组候选 '+' '.join(anchor('view/'+k+'.html',D[k]['name']+' '+k) for k in related)+'</li>')
check(indexed==set(D),'unreachable')
# 搜索只筛选已写入 HTML 的静态记录。无脚本客户端直接读取完整列表。
search_ui=r"""
<style>
#finder{position:sticky;top:0;z-index:2;background:#f6f8f5;padding:.65rem 0 .4rem;border-bottom:1px solid #cfddd5}
#finder[hidden],#foods li[hidden],#related[hidden],#nohit[hidden]{display:none}
.searchbox{display:flex;align-items:center;gap:.65rem;padding:.42rem .55rem .42rem 1rem;border:1px solid #92b7a9;border-radius:12px;background:#fff;color:#196450;box-shadow:0 2px 6px #153b2a07}
.searchbox:focus-within{outline:3px solid #c5e5d8;border-color:#006953}
.searchbox svg{width:1.3rem;flex:none}
#food-query{min-width:0;flex:1;border:none;outline:none;background:transparent;color:#152f2a;padding:.42rem 0;font:inherit}
#finder button{cursor:pointer;border:0;font:inherit;font-size:.91rem;color:#00634d;background:#e4f0e9;border-radius:8px;padding:.45rem .9rem}
#finder button:hover{background:#cce4d9}
#finder button:disabled{cursor:default;color:#65776e;background:#eef2ef}
#count{font-size:.92rem;color:#36574a;padding:.44rem .1rem 0}
#foods{margin-top:.5rem}#foods li{scroll-margin-top:8rem}#foods li:hover{background:#f0f7f2}
.pager:not([hidden]){display:flex;align-items:center;justify-content:center;gap:1rem;margin:.5rem 0}
.pager button{cursor:pointer;background:#fff;border:1px solid #a1bdb1;border-radius:8px;font:inherit;color:#00634d;padding:.4rem .85rem}
.pager button:disabled{color:#7a8b84;cursor:default;border-color:#d5e1da}
.page{font-size:.94rem;font-variant-numeric:tabular-nums}

#nohit{padding:1.25rem;background:white;border-radius:.7rem}
@media(max-width:540px){#finder{font-size:1rem}.searchbox{gap:.45rem;padding-left:.7rem}#finder button{padding:.4rem .62rem}#food-query::placeholder{font-size:.91rem}#count{font-size:.85rem}}
</style>
<form id="finder" role="search" hidden>
<div class="searchbox">
<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="10" cy="10" r="7"/><path d="M15 15L21 21"/></svg>
<input type="search" id="food-query" name="q" aria-label="搜索食材名称、别名、编码或样品特征" aria-controls="foods" enterkeyhint="search" autocomplete="off" spellcheck="false" maxlength="120" placeholder="搜索名称、别名、编码或特征">
<button id="clear-query" type="button">清空</button>
</div>
<div id="count" role="status" aria-live="polite"></div>
</form>
<noscript>可用浏览器的页内查找搜索名称、别名或食物编码。</noscript>
<p id="nohit" hidden>没有匹配的食材。请尝试简称、别名或去掉部分条件。</p>
"""
search_js=r"""
<script>
(()=>{
const el=id=>document.getElementById(id);
const form=el('finder'),input=el('food-query'),clear=el('clear-query'),list=el('foods');
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[\s,、·()\[\]【】/]+/gu,'');
// 无脚本时直接展示完整索引；支持脚本时只解析当前页的记录节点。
const raw=el('source-data').textContent;
const unescapeText=s=>s.replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#x27;/g,"'").replace(/&amp;/g,'&');
const chunks=raw.slice(raw.indexOf('<ul>')+4,raw.indexOf('</ul>')).split('<li>').slice(1);
const records=chunks.map(chunk=>{
 const markup=chunk.slice(0,chunk.lastIndexOf('</li>'));
 const label=unescapeText(markup.slice(markup.indexOf('>')+1,markup.indexOf('</a>')));
 const primary=norm(label.split(/[（(［\[·｜]/)[0]);
 const names=label.split('｜')[0].split(' · ').map(norm);
 let text=norm(label+'|'+unescapeText(markup.slice(markup.indexOf('<small>')+7,markup.indexOf('</small>'))));
 if(text.includes('无皮'))text+='|去皮';
 if(text.includes('无骨'))text+='|去骨';
 return {markup,primary,names,text,code:norm(label.split('｜')[1]||'')};
});
const fmt=n=>n.toLocaleString('zh-CN');
const pageSize=40;
let current=0,results=records,previous=null,frame=0;
function draw(move){
 const pages=Math.max(1,Math.ceil(results.length/pageSize));
 current=Math.max(0,Math.min(current,pages-1));
 const start=current*pageSize;
 list.innerHTML=results.slice(start,start+pageSize).map(r=>'<li>'+r.markup.slice(0,r.markup.indexOf('<small>'))+'</li>').join('');
 el('nohit').hidden=!!results.length;
 el('count').textContent=(input.value.trim()?'找到 ':'共 ')+fmt(results.length)+' 条记录'+(results.length?' · 显示 '+fmt(start+1)+'–'+fmt(Math.min(start+pageSize,results.length)):'');
 for(const pager of document.querySelectorAll('.pager')){
  pager.hidden=pages<=1;
  pager.querySelector('.page').textContent=(current+1)+' / '+pages;
  pager.querySelector('.prev').disabled=current===0;
  pager.querySelector('.next').disabled=current+1===pages;
 }
 if(move&&window.scrollY>0)window.scrollTo(0,0);
}
function run(){
 const value=input.value.trim();
 clear.disabled=!input.value;
 if(previous===value)return;
 const words=value.split(/[\s,，、]+/u).map(norm).filter(Boolean);
 const term=norm(value);
 if(!words.length)results=records;
 else{
  const groups=[[],[],[],[]];
  for(const row of records){
   if(!words.every(w=>row.text.includes(w)))continue;
   const rank=row.code===term||row.names.includes(term)?0:row.primary===term?1:row.primary.startsWith(words[0])?2:3;
   groups[rank].push(row);
  }
  results=groups.flat();
 }
 current=0;draw(previous!==null);previous=value;
}
for(const pager of document.querySelectorAll('.pager')){
 pager.querySelector('.prev').onclick=()=>{current--;draw(true)};
 pager.querySelector('.next').onclick=()=>{current++;draw(true)};
}
function refresh(e){if(e.isComposing)return;cancelAnimationFrame(frame);frame=requestAnimationFrame(run)}
input.addEventListener('input',refresh);
input.addEventListener('compositionend',refresh);
form.addEventListener('submit',e=>{e.preventDefault();run();input.blur()});
clear.addEventListener('click',()=>{input.value='';run();input.focus({preventScroll:true})});
input.addEventListener('keydown',e=>{if(e.key==='Escape'&&!e.isComposing){e.preventDefault();clear.click()}});
input.value=(new URLSearchParams(location.search).get('q')||'').slice(0,120);
form.hidden=false;run();
})();
</script>
"""
pager='<div class="pager" hidden><button type="button" class="prev">上一页</button><span class="page"></span><button type="button" class="next">下一页</button></div>'
fallback='<noscript id="source-data"><ul>'+''.join(listitem(k,True) for k in ordered)+'</ul><section id="related"><h2>同组名称</h2><ul>'+''.join(namehtml)+'</ul></section></noscript>'
write('names.html',html('名称索引',search_ui+pager+'<ul id="foods" class="paged"></ul>'+pager+fallback+search_js))

cats=[]; catlinks=[];md=['# 食材分类','']
for cat,entries in sorted(groups.items()):
 cid='c'+hashlib.sha256(cat.encode()).hexdigest()[:10];ids=sorted(entries,key=rank)
 page='categories/'+cid
 rc=dict(name=cat,count=len(ids),txt=link(page+'.txt'),json=link(page+'.json'),web=link(page+'.html',WEB))
 cats.append(rc);catlinks.append('<li>'+anchor(page+'.html',cat)+' · '+str(len(ids))+'</li>')
 md.append(f"- [{cat}]({rc['web']}) · [TXT]({rc['txt']}) · [JSON]({rc['json']})")
 write(page+'.json',dump([summary[k]for k in ids]))
 write(page+'.txt',cat+'\n'+'\n\n'.join(textitem(k)for k in ids))
 write(page+'.html',html(cat,head+'<ul>'+''.join(listitem(k,True) for k in ids)+'</ul>'))
write('categories/index.md','\n'.join(md));write('categories/index.json',dump(cats))
grid='<ul class="grid">'+''.join(catlinks)+'</ul>'
write('categories/index.html',html('按分类查找',grid))
demo={'牛后腿肉':'082103','鸡胸脯肉':'091112','鸡心':'091203','鸡肝':'091201','猪肉（瘦）':'081110','鲅鱼':'121223','鲅鱼肉':'121263','西兰花':'045217','小麦粉':'011201x','黑芝麻':'072017'}
quick=[];md=[]
for t,k in demo.items():
 check(k in byname[t] and t in short,(t,k))
 quick.append('<li>'+anchor('view/'+k+'.html',D[k]['name'])+' · '+anchor('names/'+t+'.txt','同名条目')+'</li>')
 md.append(f"- [{t}候选]({short[t]}) · [{k} 网页]({rowlinks(k)['web']}) · [TXT]({rowlinks(k)['txt']}) · [JSON]({rowlinks(k)['json']})")
write('index.html',html('中国食物营养查询','<p>《中国食物成分表》第六版双册 · '+str(len(F))+' 个食材索引 · '+str(count)+' 个营养数据位置</p><p>'+anchor('names.html','按名称、生熟、带皮或去皮查找')+'　<a href="'+GH+'AI_QUERY.md">AI 查询说明</a></p><h2>常用查询</h2><ul class="grid">'+''.join(quick)+'</ul><h2>按分类查找</h2>'+grid+'<p>同名样品分别列出。微量、未检测和空白均不等于零。</p>'))
write('AI_QUERY.md',f"""# 中国食物营养查询

[查询首页]({WEB}) · [按名称查找]({WEB}names.html) · [分类目录]({WEB}categories/index.html)

显示名直接列出同码样品明确标注的生熟、保存、去皮去骨等属性。原名仍可检索。未列出的属性不可默认。购入时带壳、制样去壳的食品按取样状态显示。\n\n1. 已知名称时先尝试 {RAW}names/鸡心.txt ，将“鸡心”换成所需名称，中文可用 UTF-8 URL 编码。结果列出候选及绝对链接。若找不到，请改用[小分类索引]({RAW}categories/index.json)或[完整名称索引]({RAW}index.json)，也可在[文本索引]({RAW}index.txt)中查代码、英文名或俗称。组级名称只是查找线索。
2. 已知查询编号时可直接读 {RAW}text/091203.txt 或 {RAW}foods/091203.json ，替换文件名中的编号。保留前导零和 x。Raw 不通时打开 {WEB}view/091203.html 或 {WEB}text/091203.txt 。所有页面均可直接读取，无需脚本或 SQL。
3. 名称末尾的“完整数据”表示已归集对应专项表的有效数值，不表示所有营养素均有测定。source_sample_id 指向原专项记录，勿重复相加。representative_source 表示该项取自独立的同类代表值，不等同于本批次实测，也不要与来源项重复相加。同名、部位、产地、生熟或品牌不同要分别列出。无法确定时先问使用者。同码内各表按 sample_id 分块，不能把相同指标加在一起。没有统一编码的专项表以 SAMPLE- 编号单列，不单凭名称拼入。FOOD- 独立名称条目可能没有测量值。
4. 全量查询读完所有样品和全部指标。按各自单位、基准、百分比分母报告。value 是数值，decimals 是小数位，symbol 是符号。0 为数字零，Tr 按表区分未检出、微量或未检出，— 为未检测，- 为短横线，un 为无可用值，空白保持为空。* 保留书中星号，含义依所在表而定。不能用零填缺失数据。读取失败或没有数据时明确说明，禁止编造数值。
5. 示例只展示一个查询编号，不代表唯一匹配。食物组成数据来自第六版两册及相应数值校订。

"""+'\n'.join(md))
for term in ('参考','估算','存疑','裁定','待核','修订','待审','项目决定'):
 check(not any(term in dump(d)for d in D.values()),term)
check(linkset<=paths,sorted(linkset-paths)[:3])
check(len({p.lower()for p in paths})==len(paths),'case collision')
check(count==Q('select count(*) from measurements').fetchone()[0],'measurement count')
check(before==digest('food.sqlite3'),'database changed')
# 第二次从 SQLite 独立逐格对照磁盘 JSON 和 TXT。
checked=0
for k in ordered:
 data=json.loads((work/('foods/'+k+'.json')).read_text(encoding='utf8'))
 txt=(work/('text/'+k+'.txt')).read_text(encoding='utf8').splitlines()
 check(data['id']==k and data['food_id']in F,k)
 for a in data['samples']:
  sid=a['sample_id']
  actual=list(Q("select sample_id,field_key,field_name,value,decimals,unit,basis,denominator,status from food_search where sample_id='"+sid.replace("'","''")+"' order by field_key"))
  check(len(actual)==len(a['nutrients']),sid)
  for r,n in zip(actual,a['nutrients']):
   check(n==nutrient(r) and line(n) in txt,(sid,n['key']));checked+=1
check(checked==count,'roundtrip')
report=dict(integrated_records=len(complete),integrated_values=len(integrated),representative_links=len(linked),enriched_names=sum(d["name"]!=d["original_name"] for d in summary.values()),database_sha256=before,food_ids=len(F),codes=Q('select count(*)from codes').fetchone()[0],records=len(D),samples=len(sample),uncoded_samples=sum(not a['food_code']for a in sample.values()),categories=len(cats),cells=count,verified=checked,numeric=Q('select count(value) from measurements').fetchone()[0],name_paths=len(short),missing_links=0,duplicate_samples=0,unreachable=0)
write('validation.json',json.dumps(report,indent=2))
print(report,flush=True)
for name in sorted({p.split('/')[0] for p in paths}):
 dst=root/name;src=work/name
 if src.is_dir():
  if dst.exists():
   check(not dst.is_symlink() and all(z.suffix in {'.json','.txt','.html','.md'}for z in dst.rglob('*')if z.is_file()),dst)
   dst.rename(work/('old-'+name))
  src.rename(dst)
 else:os.replace(src,dst)

