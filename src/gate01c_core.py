import math, re, json, sqlite3
from datetime import datetime, date
from collections import Counter

SPECS = {'FFIN_CANDLES': ('tickers', {'H4':'4H','D1':'1D','W1':'1W'}, 'time'),
         'FFIN_VN500': ('companies', {'price_history_daily':'1D'}, 'date')}

def classify_time(value):
    if not isinstance(value,str): return None, None
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
            return date.fromisoformat(value).isoformat(), 'DATE_ONLY'
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?',value): return None,None
        t=datetime.fromisoformat(value.replace('Z','+00:00'))
        return t.isoformat(), 'OFFSET_PRESENT' if t.tzinfo else 'LOCAL_CLOCK_UNVERIFIED'
    except ValueError: return None,None

def validate_bar(row, time_key):
    if not isinstance(row,dict): return None,'ROW_NOT_OBJECT'
    raw=row.get(time_key); stamp,kind=classify_time(raw)
    if stamp is None: return None,'TIMESTAMP_UNSUPPORTED'
    nums=[]
    for k in ('open','high','low','close','volume'):
        v=row.get(k)
        if isinstance(v,bool) or not isinstance(v,(int,float,str)): return None,'NUMERIC_INVALID'
        try: v=float(v)
        except (ValueError,OverflowError): return None,'NUMERIC_INVALID'
        if not math.isfinite(v): return None,'NUMERIC_INVALID'
        nums.append(v)
    o,h,l,c,v=nums
    if min(o,h,l,c)<=0 or h<max(o,c,l) or l>min(o,c,h) or v<0: return None,'OHLCV_INVALID'
    return (stamp,kind,raw,o,h,l,c,v),None

def audit_source(obj, source, db):
    root,frames,time_key=SPECS[source]
    if not isinstance(obj,dict) or not isinstance(obj.get(root),dict): raise ValueError('ROOT_SCHEMA_CHANGED')
    summary=[]; inventory=[]; issues=[]; samples=[]; rejected=[]; reasons=Counter()
    for symbol, item in obj[root].items():
        code_ok=isinstance(symbol,str) and re.fullmatch(r'[A-Z][A-Z0-9]{2}',symbol) is not None
        info=item.get('info',{}) if isinstance(item,dict) else {}
        info=info if isinstance(info,dict) else {}
        hints={k:str(v)[:150] for k,v in info.items() if str(k).lower() in ('exchange','market','floor','exchange_code','stock_exchange','san','type','industry','name')}
        inventory.append(dict(source=source,symbol=str(symbol),symbol_shape_valid=bool(code_ok),metadata_hints=json.dumps(hints,ensure_ascii=False),info_keys=','.join(map(str,info))[:500]))
        if not isinstance(item,dict):
            issues.append(dict(source=source,symbol=symbol,path=root,reason='ENTRY_NOT_OBJECT')); continue
        for key,interval in frames.items():
            raw=item.get(key); path=f'{root}/{symbol}/{key}'
            if not isinstance(raw,list):
                issues.append(dict(source=source,symbol=symbol,path=path,reason='MISSING_OR_UNSUPPORTED_SERIES',actual_type=type(raw).__name__)); continue
            if not raw: issues.append(dict(source=source,symbol=symbol,path=path,reason='EMPTY_SERIES'))
            # Per-series buffers only; duplicates all quarantined, not silently resolved.
            good=[]; counts=Counter(); bad=Counter()
            for row in raw:
                rec,err=validate_bar(row,time_key)
                if not code_ok: err='SYMBOL_SHAPE_INVALID'
                if err:
                    bad[err]+=1
                    if len(rejected)<500: rejected.append(dict(source=source,path=path,reason=err,raw=str(row)[:300]))
                else: good.append(rec); counts[rec[0]]+=1
            unique=[]
            for rec in good:
                if counts[rec[0]]>1:
                    bad['DUPLICATE_TIMESTAMP']+=1
                    if len(rejected)<500: rejected.append(dict(source=source,path=path,reason='DUPLICATE_TIMESTAMP',raw=rec[2]))
                else: unique.append(rec)
            assert len(raw)==len(unique)+sum(bad.values())
            reasons.update(bad); stamps=[r[0] for r in unique]; kinds=Counter(r[1] for r in unique)
            summary.append(dict(source=source,symbol=symbol,interval=interval,path=path,rows=len(raw),valid=len(unique),rejected=sum(bad.values()),first=min(stamps,default=''),last=max(stamps,default=''),timestamp_kinds=json.dumps(kinds),reasons=json.dumps(bad)))
            # Retain only date-only daily bars for comparison; no timezone or price conversion.
            if interval=='1D':
                db.executemany('INSERT INTO daily VALUES (?,?,?,?,?,?,?,?)', ((source,symbol,r[0],*r[3:]) for r in unique if r[1]=='DATE_ONLY'))
            if len(samples)<500:
                samples.extend(dict(source=source,symbol=symbol,interval=interval,raw_time=r[2],timestamp_kind=r[1],open=r[3],high=r[4],low=r[5],close=r[6],volume=r[7]) for r in unique[:min(3,500-len(samples))])
    db.commit()
    return dict(series=summary,inventory=inventory,issues=issues,samples=samples,rejected=rejected,reasons=dict(reasons),root_entries=len(obj[root]),scan_complete=True)

def make_db(path=':memory:'):
    db=sqlite3.connect(path)
    db.execute('CREATE TABLE daily(source TEXT,symbol TEXT,day TEXT,o REAL,h REAL,l REAL,c REAL,v REAL,PRIMARY KEY(source,symbol,day)) WITHOUT ROWID')
    return db

def compare_daily(db):
    # Same publisher, not independent. Compare raw values only, do not normalize automatically.
    q='''SELECT a.symbol,COUNT(*) AS overlaps,MIN(b.c/a.c) AS min_close_ratio,MAX(b.c/a.c) AS max_close_ratio,AVG(b.c/a.c) AS mean_close_ratio,
    SUM(CASE WHEN ABS(a.c-b.c)<=0.000001*MAX(a.c,b.c) THEN 1 ELSE 0 END) AS same_close,
    SUM(CASE WHEN ABS(a.v-b.v)<=0.000001*MAX(a.v,b.v,1) THEN 1 ELSE 0 END) AS same_volume
    FROM daily a JOIN daily b ON a.symbol=b.symbol AND a.day=b.day WHERE a.source='FFIN_CANDLES' AND b.source='FFIN_VN500' GROUP BY a.symbol'''
    cur=db.execute(q); return [dict(zip([x[0] for x in cur.description],r)) for r in cur]
