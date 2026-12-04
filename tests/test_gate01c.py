from src.gate01c_core import audit_source, classify_time, validate_bar, make_db, compare_daily

def test_gate01c():
    def bar(t='2024-01-02',c=10): return dict(time=t,date=t,open=10,high=12,low=9,close=c,volume=100)
    db=make_db()
    a=audit_source({'tickers':{'VND':{'D1':[bar()], 'H4':[bar('2024-01-02 08:00:00'),bar('2024-01-02 12:00:00')],'W1':[bar(),bar()]},'FPT':{'D1':[bar(c=99)]}},'crypto_gold':{'BTC':{'D1':[bar()]}}},'FFIN_CANDLES',db)
    b=audit_source({'companies':{'VND':{'price_history_daily':[bar()]},'AAA':{'price_history_daily':[bar('bad')]}}},'FFIN_VN500',db)
    assert a['root_entries']==2 and a['scan_complete']
    assert sum(x['valid'] for x in a['series'])==3
    assert sum(x['rejected'] for x in a['series'])==3
    assert a['reasons']=={'DUPLICATE_TIMESTAMP':2,'OHLCV_INVALID':1}
    assert all(x['symbol']!='BTC' for x in a['inventory'])
    assert classify_time('2024-01-02 08:00:00')==('2024-01-02T08:00:00','LOCAL_CLOCK_UNVERIFIED')
    assert classify_time('2024-01-02T08:00:00+07:00')[1]=='OFFSET_PRESENT'
    assert b['reasons']=={'TIMESTAMP_UNSUPPORTED':1}
    assert compare_daily(db)[0]['same_close']==1
    assert validate_bar(bar(c=float('nan')),'time')[1]=='NUMERIC_INVALID'
    try: audit_source({'wrong':{}},'FFIN_CANDLES',db)
    except ValueError: pass
    else: raise AssertionError('root guard')
    db.close()
