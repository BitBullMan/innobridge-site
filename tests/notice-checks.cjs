const test = require('node:test');
const assert = require('node:assert/strict');
const {check} = require('../scripts/check-notices.cjs');
const [us,uk,eu] = window.sanctionsNotices;
test('preserve previous evidence on timeout, challenge and date change',()=>{
  const text = 'MEXC Global. The amended order extends the effective date of the prior order by 30 days, to January 9, 2027.';
  const ok = check(us,null,()=>text,'first');
  assert.equal(ok.status,'matched');
  for(const body of ['<html>challenge</html>',text.replace('January','February'),text.replace('Global.','Global!')]){
    const changed = check(us,ok,()=>body,'later');
    assert.equal(changed.status,'review');
    assert.equal(changed.verified,'first');
  }
  assert.equal(check(us,ok,()=>{throw Error('timeout')},'later').status,'unavailable');
});
test('ownership and EU fallback',()=>{
  assert.equal(check(uk,null,()=>"OFSI considers that the HTX cryptocurrency exchange is subject to the UK's financial sanctions due to its ownership by Huobi",'now').status,'matched');
  assert.equal(check(eu,null,url=>{
    if(url!==eu.fallback) throw Error('empty');
    return 'Annex XLV <td>HTX (HUOBI GLOBAL SA)</td><td>23.8.2026</td>';
  },'now').status,'matched');
});
