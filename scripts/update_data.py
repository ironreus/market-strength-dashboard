import os,json,csv,io,datetime,time,urllib.request
ROOT=os.path.dirname(os.path.dirname(__file__));DATA=os.path.join(ROOT,"data");os.makedirs(DATA,exist_ok=True)
UA={"User-Agent":"Mozilla/5.0 market-strength-dashboard/4.0"};TODAY=datetime.datetime.now(datetime.timezone.utc).astimezone().date()
def get(u,t=45,n=3):
    for i in range(n):
        try:
            r=urllib.request.Request(u,headers=UA)
            with urllib.request.urlopen(r,timeout=t) as x:return x.read().decode()
        except Exception:
            if i==n-1:raise
            time.sleep(2*(i+1))
def load(p,d):
    try:
        with open(p,encoding="utf-8") as f:return json.load(f)
    except:return d
def save(p,d):
    with open(p,"w",encoding="utf-8") as f:json.dump(d,f,ensure_ascii=False,indent=2)
def fred(s):
    st=(TODAY-datetime.timedelta(days=730)).isoformat();u=f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}&cosd={st}&coed={TODAY.isoformat()}"
    a=[r for r in csv.DictReader(io.StringIO(get(u))) if r.get(s) not in ("",".",None)]
    if not a:raise ValueError(s+" empty")
    return float(a[-1][s]),a[-1].get("observation_date") or a[-1].get("DATE")
def prev(h,k):
    for r in reversed(h["records"]):
        x=r.get("metrics",{}).get(k,{})
        if isinstance(x,dict) and isinstance(x.get("numeric"),(int,float)):return x["numeric"]
def sc(v,p,inv=False):
    if p is None:return 0
    z=(v-p)/max(abs(p),1e-9);z=-z if inv else z
    return 2 if z>.05 else 1 if z>.01 else -2 if z<-.05 else -1 if z<-.01 else 0
def mk(n,v,s,tr,why,o,num=None):
    d={"name":n,"value":v,"score":max(-2,min(2,int(s))),"trend":tr,"reason":why,"obs_date":o}
    if num is not None:d["numeric"]=num
    return d
h=load(os.path.join(DATA,"history.json"),{"records":[]});old=load(os.path.join(DATA,"latest.json"),{}).get("record",{}).get("metrics",{});out={};err=[]
for k,s,n,inv in [("M1","M1SL","M1",0),("M2","M2SL","M2",0),("RES","WRESBAL","Reserve Balances",0),("Y10","DGS10","미국 10년물 금리",1),("DXY","DTWEXBGS","달러지수(DXY 대용)",0)]:
    try:
        v,o=fred(s);p=prev(h,k);out[k]=mk(n,f"{v:,.3f}",sc(v,p,inv),"상승" if p is None or v>p else "하락","직전 관측값 대비 변화",o,v)
    except Exception as e:err.append(k+":"+str(e))
try:
    u="https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?filter=account_type:eq:Treasury%20General%20Account%20(TGA)%20Closing%20Balance&sort=-record_date&page%5Bsize%5D=10"
    r=json.loads(get(u))["data"][0];v=float(r["open_today_bal"].replace(",","").replace("$",""));o=r["record_date"];p=prev(h,"TGA");out["TGA"]=mk("TGA",f"{v:,.0f}백만달러",sc(v,p,1),"하락" if p is not None and v<p else "상승","TGA 감소를 유동성에 우호적으로 해석",o,v)
except Exception as e:err.append("TGA:"+str(e))
try:
    d=json.loads(get("https://markets.newyorkfed.org/api/rp/reverserepo/all/results/latest.json"));rows=d.get("repo",d.get("data",d if isinstance(d,list) else []));rows=[rows] if isinstance(rows,dict) else rows;r=rows[0]
    raw=next((r[k] for k in ("amountAccepted","totalAmtOutstanding","totalAmount","amount") if r.get(k) not in (None,"")),None)
    if raw is None:raise ValueError("RRP amount field not found")
    v=float(str(raw).replace(",","").replace("$",""));o=next((r[k] for k in ("operationDate","operation_date","effectiveDate") if r.get(k)),TODAY.isoformat());p=prev(h,"RRP");out["RRP"]=mk("RRP",f"{v:,.3f}백만달러",sc(v,p,1),"하락" if p is not None and v<p else "상승","RRP 감소를 유동성에 우호적으로 해석",o,v)
except Exception as e:err.append("RRP:"+str(e))
try:
    d=json.loads(get("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin&vs_currencies=krw&include_24hr_change=true"));v=float(d["bitcoin"]["krw"]);c=float(d["bitcoin"]["krw_24h_change"]);out["BTC"]=mk("비트코인 사이클",f"{v:,.0f}원",2 if c>3 else 1 if c>.5 else -2 if c<-3 else -1 if c<-.5 else 0,"24시간 "+("상승" if c>0 else "하락" if c<0 else "보합"),"24시간 가격 변화 보조점수",TODAY.isoformat(),v)
except Exception as e:err.append("BTC:"+str(e))
try:
    v=float(json.loads(get("https://api.alternative.me/fng/?limit=1"))["data"][0]["value"]);out["SENT"]=mk("시장심리",f"{v:.1f}/100",2 if v>=75 else 1 if v>=55 else -2 if v<25 else -1 if v<45 else 0,"탐욕" if v>=55 else "공포" if v<45 else "중립","Alternative.me 공포·탐욕지수",TODAY.isoformat(),v)
except Exception as e:err.append("SENT:"+str(e))
manual=load(os.path.join(DATA,"manual_overrides.json"),{})
for k,n in [("EARN","기업실적"),("AI","AI 투자 사이클"),("KOSPI","외국인 코스피 순매수")]:
    x=manual.get(k,{});out[k]=mk(n,x.get("value","수동 입력"),x.get("score",0),"수동",x.get("reason","수동 입력"),x.get("obs_date","-"))
for k,n in [("M1","M1"),("M2","M2"),("RRP","RRP"),("TGA","TGA"),("RES","Reserve Balances"),("EARN","기업실적"),("AI","AI 투자 사이클"),("BTC","비트코인 사이클"),("Y10","미국 10년물 금리"),("DXY","달러지수(DXY 대용)"),("KOSPI","외국인 코스피 순매수"),("SENT","시장심리")]:
    if k not in out:out[k]=old.get(k,mk(n,"수집 실패",0,"-","데이터 수집 실패","-"))
rec={"date":TODAY.isoformat(),"total":sum(x.get("score",0) for x in out.values()),"metrics":out,"errors":err}
save(os.path.join(DATA,"latest.json"),{"generated_at":datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec="seconds"),"record":rec})
h["records"]=[r for r in h["records"] if r.get("date")!=rec["date"]]+[rec];h["records"]=h["records"][-730:];save(os.path.join(DATA,"history.json"),h)
print("TOTAL",rec["total"],"ERRORS",len(err))
for e in err:print("WARN",e)
