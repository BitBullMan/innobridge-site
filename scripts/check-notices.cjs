const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
global.window = {};
require('../assets/sanctions-notices.js');
const file = __dirname + '/../data/notice-checks.json';
const checks = {
  special_measure: /MEXC Global.{0,600}extends the effective date of the prior order by 30 days, to January 9, 2027\./i,
  ownership: /OFSI considers that the HTX cryptocurrency exchange is subject to the UK.s financial sanctions due to its ownership by Huobi/i,
  annex_listing: /HTX\s*\(HUOBI GLOBAL SA\)\s*23\.8\.2026/i
};
function verify(kind, raw) {
  const text = raw.replace(/<[^>]*>/g,' ').replace(/&nbsp;|&#160;/g,' ').replace(/&#8217;|&rsquo;/g,"'").replace(/\s+/g,' ');
  const match = text.match(checks[kind]);
  if (!match || (kind === 'annex_listing' && !text.includes('Annex XLV'))) return null;
  return createHash('sha256').update(match[0]).digest('hex');
}
function download(url) {
  const opts = {maxBuffer:16*1024*1024,timeout:150000};
  const bytes = execFileSync('curl',['--proto','=https','-fsS','--retry','1','--retry-all-errors','--max-time','65',url],opts);
  if (!bytes.length) throw Error('empty response');
  if (bytes.subarray(0,5).toString() === '%PDF-') {
    return execFileSync('pdftotext',['-layout','-','-'],{...opts,input:bytes}).toString();
  }
  return bytes.toString();
}
function check(row, previous, fetchText, now) {
  const result = {checked:now,status:'unavailable'};
  if (previous?.verified) Object.assign(result,{verified:previous.verified,digest:previous.digest});
  for (const url of [row.url.split('#')[0],row.fallback].filter(Boolean)) {
    try {
      const raw = fetchText(url);
      const digest = verify(row.kind,raw);
      if (!digest || (result.digest && digest !== result.digest)) {
        result.status = 'review';
        break;
      }
      return {checked:now,status:'matched',verified:now,digest};
    } catch (e) { console.warn(row.kind,e.message.slice(0,120)); }
  }
  return result;
}
if (require.main === module) {
  const prior = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file)) : {};
  const report = {};
  for (const row of window.sanctionsNotices) {
    const key = row.url;
    const item = check(row,prior[key],download,new Date().toISOString());
    report[key] = item;
    console.log(row.label,item.status);
    if (item.status !== 'matched') process.exitCode = 1;
  }
  fs.writeFileSync(file,JSON.stringify(report,null,2)+'\n');
}
module.exports = {check};
