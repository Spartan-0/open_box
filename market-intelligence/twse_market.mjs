// Taiwan Stock Exchange Open Government Data (daily after-market, not intraday).
// Dataset attributions: https://data.gov.tw/en/datasets/11548 and https://data.gov.tw/en/datasets/11764.
export const TWSE_PRICE="https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL";
export const TWSE_VALUE="https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL";
export const TWSE_SEED=new URL("./twse_seed.json",import.meta.url).href;
export const TWSE_CACHE="https://raw.githubusercontent.com/Spartan-0/open_box/market-data-cache/market-intelligence/public/twse_latest.json";
const KNOWN_TW=[
  [/\b(wistron|3231(?:\.TW)?)\b/i,"3231","Wistron"],
  [/\b(foxconn|hon hai|2317(?:\.TW)?)\b/i,"2317","Hon Hai / Foxconn"],
  [/\b(tsmc taiwan|taiwan semiconductor taiwan|2330(?:\.TW)?)\b/i,"2330","TSMC (Taiwan listing)"]
];
const QUOTE=/\b(buy|sell|invest|investment|stock|stocks|share|shares|price|quote|trend|valuation|market data|latest|momentum)\b/i;
export function resolveTaiwan(question){
  const q=question.trim();
  const pattern=/(?:^|[^A-Za-z0-9])([0-9]{4,6}[A-Za-z]?)\.TW(?:$|[^A-Za-z0-9])/i;
  const explicit=q.match(pattern);
  const known=KNOWN_TW.find(([re])=>re.test(q));
  if(explicit&&known&&explicit[1].toUpperCase()===known[1])return {code:known[1],name:known[2]};
  if(explicit)return {code:explicit[1].toUpperCase(),name:"TWSE "+explicit[1].toUpperCase()};
  if(!QUOTE.test(q))return null;
  if(known)return {code:known[1],name:known[2]};
  const generic=q.match(/(?:^|[^A-Za-z0-9])([0-9]{4,6}[A-Za-z]?)(?:$|[^A-Za-z0-9])/i);
  if(generic&&/\b(taiwan|twse|taiwanese)\b/i.test(q))return {code:generic[1].toUpperCase(),name:"TWSE "+generic[1].toUpperCase()};
  return null;
}
export function dateISO(raw){
  const s=String(raw??"").trim();
  let year,month,day;
  if(/^\d{7}$/.test(s)){year=1911+Number(s.slice(0,3));month=Number(s.slice(3,5));day=Number(s.slice(5,7));}
  else if(/^\d{8}$/.test(s)){year=Number(s.slice(0,4));month=Number(s.slice(4,6));day=Number(s.slice(6,8));}
  else if(/^\d{4}-\d{2}-\d{2}$/.test(s)){[year,month,day]=s.split("-").map(Number);}
  else return null;
  const date=new Date(Date.UTC(year,month-1,day));
  return date.getUTCFullYear()===year&&date.getUTCMonth()===month-1&&date.getUTCDate()===day?date.toISOString().slice(0,10):null;
}
export function num(value){
  if(value==null||String(value).trim()==="")return null;
  const s=String(value).trim().replace(/,/g,"");
  if(!/^[+-]?\d+(?:\.\d+)?$/.test(s))return null;
  const n=Number(s);
  return Number.isFinite(n)?n:null;
}
function latestRow(rows,code){
  if(!Array.isArray(rows))return null;
  return rows.filter(r=>String(r?.Code).trim()===code&&dateISO(r.Date)&&dateISO(r.Date)<=new Date().toISOString().slice(0,10))
  .sort((a,b)=>dateISO(b.Date).localeCompare(dateISO(a.Date)))[0]??null;
}
export function selectQuote(prices,values,code){
  const p=latestRow(prices,code);
  if(!p)return null;
  const close=num(p.ClosingPrice),avg=num(p.MonthlyAveragePrice);
  if(close==null||close<=0)return null;
  const v=latestRow(values,code);
  const sameDate=v&&dateISO(v.Date)===dateISO(p.Date);
  return {code,name:String(p.Name??code),date:dateISO(p.Date),close,monthlyAvg:avg>0?avg:null,
    pe:sameDate?num(v.PEratio):null,pb:sameDate?num(v.PBratio):null,yield:sameDate?num(v.DividendYield):null};
}
async function getJSON(url,timeout=5000){
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),timeout);
  try {
    const res=await fetch(url,{signal:controller.signal,credentials:"omit",cache:"no-cache"});
    if(!res.ok)throw Error("Data source unavailable");
    return await res.json();
  } finally {clearTimeout(timer);}
}
export async function fetchQuote(code,{get=getJSON}={}){
  const result=await Promise.allSettled([get(TWSE_PRICE),get(TWSE_VALUE)]);
  if(result[0].status==="fulfilled"){
    const quote=selectQuote(result[0].value,result[1].status==="fulfilled"?result[1].value:[],code);
    if(quote)return {...quote,delivery:"direct exchange API"};
  }
  try {
    const snapshot=await get(TWSE_CACHE);
    if(snapshot.kind!=="twse-open-data-snapshot")throw Error("Wrong snapshot");
    const quote=selectQuote(snapshot.prices,snapshot.valuations,code);
    if(quote)return {...quote,delivery:"cached exchange snapshot",collectedAt:snapshot.collected_at};
  } catch {}
  try {
    const snapshot=await get(TWSE_SEED);
    if(snapshot.kind!=="twse-open-data-snapshot")throw Error("Wrong snapshot");
    const quote=selectQuote(snapshot.prices,snapshot.valuations,code);
    if(quote)return {...quote,delivery:"dated website fallback (may be stale; external refresh unavailable)",collectedAt:snapshot.collected_at};
  } catch {}
  return null;
}
export function formatQuote(label,q){
  const f=n=>n===null?"Unavailable":n.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});
  const relative=q.monthlyAvg===null?null:(q.close/q.monthlyAvg-1)*100;
  return [
    label+" ("+q.code+".TW) — TWSE daily after-market data",
    "Trading date: "+q.date+" (Taiwan) | "+q.delivery+(q.collectedAt?" | snapshot collected "+q.collectedAt:""),
    "Close: NT$"+f(q.close)+"\nMonthly average: "+(q.monthlyAvg===null?"Unavailable":"NT$"+f(q.monthlyAvg))+
      "\nRelative to monthly average: "+(relative===null?"Unavailable":(relative>0?"+":"")+f(relative)+"%"),
    "P/E: "+f(q.pe)+" | P/B: "+f(q.pb)+" | dividend yield: "+(q.yield===null?"Unavailable":f(q.yield)+"%"),
    "Research interpretation: "+(relative===null?"No monthly comparison available.":relative<0?"The close is below the exchange's reported monthly average. This is not a buy signal.":relative>0?"The close is above the exchange's reported monthly average. This is not a buy signal.":"The close equals the reported monthly average."),
    "This is a completed-session observation, not live intraday pricing. No validated forecast or personalized buy/sell recommendation. Review earnings, orders, cash flows, valuation, risks and recent sourced events before any decision.",
    "Sources: Taiwan Stock Exchange, Open Government Data License v1.0.\n"+TWSE_PRICE+"\n"+TWSE_VALUE+"\nhttps://data.gov.tw/en/datasets/11548\nhttps://data.gov.tw/en/datasets/11764"
  ].join("\n\n");
}
export async function answerTWSE(question,{get=getJSON}={}){
  const match=resolveTaiwan(question);
  if(!match)return null;
  if(/\b(what if|suppliers?|supply.chain|ceo|contract|news|headlines)\b/i.test(question)&&!QUOTE.test(question))return null;
  const q=await fetchQuote(match.code,{get});
  return q?formatQuote(match.name,q):match.name+" ("+match.code+".TW): the latest official exchange data could not be retrieved. No price or buy/sell recommendation has been generated. Check the dated TWSE data at "+TWSE_PRICE;
}
