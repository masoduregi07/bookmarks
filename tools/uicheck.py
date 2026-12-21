"""UI 쏠림 검사 — 버튼·라벨·칩 안의 글자/아이콘이 위아래로 치우쳤는지 픽셀로 잰다.
사용: python3 tools/uicheck.py [--all] [--studio|--practice]   --studio = 작업실(studio.html) · --practice = 연습실(practice.html)
        (chromium + webkit, 데스크톱 · iPad)
기준: 상자 안쪽 여백 위/아래 차이 > 2px(webkit=iPad · 글자 모양 차이 허용) · 2.5px(chromium · 리눅스 글꼴 렌더 차이) 이면 FAIL.
제외: 아래 테두리 없는 탭(아래 판과 이어짐) · 안쪽 그림자 띠 · 가려진 요소. --all 은 통과 항목도 출력."""
import asyncio,sys,os
import numpy as np
from playwright.async_api import async_playwright
from PIL import Image
HERE=os.path.dirname(os.path.abspath(__file__));URL='file://'+os.path.join(HERE,'..','index.html')
TABS=['film','anim','fig','game','3d','photo','pin']
SEL='button:not(.xb),a,label,.o,.chip,.pbbm,.toast,.w>.tt,kbd'
TOL={'webkit':2.0,'chromium':2.5}
SCENES=[('main',None),('menu',('click','#menuBtn'))]+[(f'filter:{t}',('flt',t)) for t in TABS if t!='3d']+[('grid',('click','#toolBtn|#gBtn')),('settings',('click','#setBtn')),('links',('click','#lnkBtn')),('log',('click','#calBtn')),('fav',('click','#favOpenBtn')),('timer',('click','#tmrBtn')),('draw',('click','#toolBtn|#dBtn')),('measure',('click','#toolBtn|#mBtn')),('tool3d',('click','[data-tab="3d"]|#toolBtn'))]
if '--studio' in sys.argv:
  URL=URL.replace('index.html','studio.html');SEL='.bt,.w .tt,.ln,.w.h .tx,.sc'
  SCENES=[('main',None),('ana',('click','[data-v=ana]')),('settings',('click','#setBtn')),('import',('click','#bImp'))]
if '--practice' in sys.argv:
  URL=URL.replace('index.html','practice.html');SEL='.bt,.w .tt,.ln,.w.h .tx,.sc'
  SCENES=[('box',None),('answer',('click','#show')),('line',('click','[data-v=pr]')),('settings',('click','#setBtn'))]
async def scene(pg,s):
  if s is None:return
  k,v=s
  if k=='flt':
    await pg.evaluate(f"document.querySelector('[data-tab=\"{v}\"]')?.click()");await pg.wait_for_timeout(500)
    await pg.evaluate(f"document.querySelector('[data-tab=\"{v}\"]')?.click()")
  else:
    for q in v.split('|'):await pg.evaluate(f"document.querySelector('{q}')?.click()")
  await pg.wait_for_timeout(500)
async def measure(pg,shot):
  boxes=await pg.evaluate("""(S)=>[...document.querySelectorAll(S)].filter(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);return r.width>8&&r.height>=12&&r.height<=40&&r.bottom>0&&r.top<innerHeight&&c.visibility!=='hidden'&&+c.opacity>.3&&(e.textContent.trim()||e.querySelector('svg'))&&!e.closest('.hidden')&&c.flexDirection.indexOf('column')<0&&!/inset/.test(c.boxShadow)&&!(parseFloat(c.borderBottomWidth)==0&&parseFloat(c.borderTopWidth)>0)&&(()=>{const h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);return h&&(h===e||e.contains(h))})()&&(()=>{const bw=parseFloat(c.borderTopWidth)+parseFloat(c.borderBottomWidth),bg=c.backgroundColor,pb=e.parentElement?getComputedStyle(e.parentElement).backgroundColor:'';return bw>0||(bg!=='rgba(0, 0, 0, 0)'&&bg!==pb)})()}).map(e=>{const r=e.getBoundingClientRect(),c=getComputedStyle(e);
    return {d:(e.id?'#'+e.id:e.tagName.toLowerCase()+(e.className&&typeof e.className=='string'?'.'+e.className.trim().split(/\\s+/).join('.'):''))+' "'+e.textContent.trim().slice(0,14)+'"',x:r.left+parseFloat(c.borderLeftWidth)+1,y:r.top+parseFloat(c.borderTopWidth),w:r.width-parseFloat(c.borderLeftWidth)-parseFloat(c.borderRightWidth)-2,h:r.height-parseFloat(c.borderTopWidth)-parseFloat(c.borderBottomWidth)}})""",SEL)
  A=np.asarray(Image.open(shot).convert('RGB')).astype(int);H,W,_=A.shape;out=[]
  for b in boxes:
    x0,y0,x1,y1=[int(round(v*2)) for v in (b['x'],b['y'],b['x']+b['w'],b['y']+b['h'])]
    x0,y0,x1,y1=max(0,x0),max(0,y0),min(W,x1),min(H,y1)
    if x1-x0<6 or y1-y0<10:continue
    px=A[y0:y1,x0:x1];flat=px.reshape(-1,3);u,c=np.unique(flat,axis=0,return_counts=True);bg=u[c.argmax()]
    ink=(np.abs(px-bg).sum(2)>150).any(1);rows=np.nonzero(ink)[0];ph=y1-y0
    if not len(rows) or len(rows)>=ph-1:continue
    t,bt=rows[0]/2,(ph-1-rows[-1])/2
    if t<1 or bt<1:continue  # 테두리·옆 요소가 걸린 경우
    out.append((abs(t-bt),t,bt,b['d']))
  # 이름표 줄: 한 줄짜리 행에서 이름표 글자줄 가운데 vs 내용 첫 글자줄 가운데 (DOM 기준 · 글자 모양 영향 없음)
  rows=await pg.evaluate('''()=>{const tb=el=>{const w=document.createTreeWalker(el,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){if(!n.textContent.trim())continue;const p=n.parentElement,c=getComputedStyle(p);if(c.fontSize==='0px'||p.closest('.vh'))continue;const g=document.createRange();g.selectNodeContents(n);const r=g.getClientRects()[0];if(r&&r.height)return {m:(r.top+r.bottom)/2,f:c.fontSize}}return null};
    return [...document.querySelectorAll('.fl .fx-row')].filter(r=>{const b=r.getBoundingClientRect();return b.height<=34&&b.height>0&&b.top>=0&&b.bottom<=innerHeight&&r.children.length>1}).map(r=>{const a=tb(r.children[0]),c=tb(r.children[1]);return a&&c&&a.f===c.f?{d:'행 "'+r.children[0].textContent.trim()+'" 이름표-내용 글자줄 차이',v:a.m-c.m}:null}).filter(Boolean)}''')
  for r in rows:out.append((abs(r['v'])*2,r['v'],0.0,r['d']))  # 글자줄은 정확값 → 1px 넘으면 FAIL(×2로 기준에 맞춤)
  return out
async def main():
  allv='--all' in sys.argv;fails=0
  async with async_playwright() as p:
    for bn,br in (('chromium',p.chromium),('webkit',p.webkit)):
      b=await br.launch()
      for vn,vp in (('desktop',{'width':1440,'height':900}),('ipad',{'width':1194,'height':834}),('ipad-p',{'width':834,'height':1194}),('narrow',{'width':600,'height':900})):
        for sn,s in (SCENES if vn in ('desktop','ipad') else [x for x in SCENES if '--studio' in sys.argv or '--practice' in sys.argv or x[0] in ('main','menu','draw','filter:pin','grid')]):
          ctx=await b.new_context(viewport=vp,device_scale_factor=2,has_touch=vn.startswith('ipad'));pg=await ctx.new_page()
          await pg.route(lambda u:not (u.startswith('file:') or 'cdn.jsdelivr.net' in u),lambda r:r.abort())  # 글꼴(Galmuri)은 받아야 실제와 같음
          await pg.goto(URL);await pg.evaluate('document.fonts.ready');await pg.wait_for_timeout(1200);await scene(pg,s)
          await pg.add_style_tag(content='*{box-shadow:none!important}')  # 입체 그림자가 걸리면 버튼이 측정에서 빠짐
          shot='/tmp/_uicheck.png';await pg.screenshot(path=shot)
          for d,t,bt,name in await measure(pg,shot):
            bad=d>TOL[bn];fails+=bad
            if bad or allv:print(f"{'FAIL' if bad else ' ok '} {bn:8s} {vn:7s} {sn:13s} 위 {t:4.1f} 아래 {bt:4.1f}  {name}")
          await ctx.close()
      await b.close()
  print(f'== FAIL {fails}');sys.exit(1 if fails else 0)
asyncio.run(main())
