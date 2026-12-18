// Browser-side optional import of the user's research report. Nothing is uploaded.
const metrics=["return_20d_pct","return_60d_pct","return_200d_pct","volatility_60d_annualized_pct","drawdown_60d_pct"];
const TR=/\b(trend|compare|performance|return|volatility|drawdown|research|scan|investment|invest|stock|stocks|price)\b/i;
function matchesTicker(text,ticker){
  const escaped=ticker.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");
  return new RegExp("(?:^|[^A-Za-z0-9])"+escaped+"(?:$|[^A-Za-z0-9])","i").test(text);
}
export function validateTrendReport(report){
  if(report?.kind!=="open-box-trend-research"||report.schema_version!==1||!Array.isArray(report.rows)||report.rows.length>8||!Number.isFinite(Date.parse(report.generated_at))||typeof report.source!=="string")throw Error("Not an Open Box trend report");
  const seen=new Set();
  for(const row of report.rows){
    if(!/^[A-Z0-9][A-Z0-9.^=-]{0,14}$/.test(row.ticker)||seen.has(row.ticker)||!/^\d{4}-\d{2}-\d{2}$/.test(row.as_of)||!Number.isFinite(Date.parse(row.as_of))||!metrics.every(m=>Number.isFinite(row[m]))||!["positive alignment","negative alignment","mixed alignment"].includes(row.trend))throw Error("Invalid trend record");
    const ctx=row.news_context;
    if(ctx!==undefined){
      if(!["available","empty","unavailable"].includes(ctx.status)||!Number.isFinite(Date.parse(ctx.collected_at))||!Array.isArray(ctx.events)||ctx.events.length>12)throw Error("Invalid news context");
      for(const e of ctx.events){
        if(typeof e.publisher!=="string"||!Array.isArray(e.tags)||!e.tags.every(t=>typeof t==="string")||!Number.isFinite(Date.parse(e.published_at))||Date.parse(e.published_at)>Date.parse(ctx.collected_at)||typeof e.url!=="string"||!/^https:\/\//i.test(e.url))throw Error("Invalid event provenance");
      }
    }
    seen.add(row.ticker);
  }
  return report;
}
export function answerTrendQuestion(report,question){
  if(!report)return null;
  const q=question.trim();
  const rows=report.rows.filter(r=>matchesTicker(q,r.ticker));
  if(/\b(news|headlines|announcements|recent events)\b/i.test(q)&&rows.length&&!/\bwhat if\b/i.test(q)){
    return rows.map(r=>{
      const ctx=r.news_context;
      if(!ctx)return r.ticker+": no recent-news context was collected in this report.";
      return r.ticker+" | news context as of "+ctx.collected_at+" | "+ctx.status+"\n"+
        (ctx.events.length?ctx.events.slice(0,6).map(e=>e.published_at+" | "+e.publisher+" | "+e.tags.join(", ")+"\n"+e.url).join("\n"):"No eligible event links.");
    }).join("\n\n")+"\nProvider-associated keyword tags only; verify source articles. Not confirmed company events or a market forecast.";
  }
  if(!rows.length&&!TR.test(q)&&!/^compare$/i.test(q))return null;
  // For graph/news questions, let the graph engine answer.
  if(/\b(supplier|suppliers|supply.chain|ceo|news|headline|contract|materials?|legal|shortage|what if|competitor)\b/i.test(q))return null;
  // Do not misrepresent unknown symbols as known.
  if(!rows.length&&!/\b(compare|all|scan|watchlist)\b/i.test(q))return "No matching ticker in the loaded report. Run the Market Lab for the desired symbols and load a new trend_report.json. No prediction or recommendation.";
  const chosen=rows.length?rows:report.rows;
  const lines=chosen.map(r=>r.ticker+" | as of "+r.as_of+" | "+r.trend+
    "\n20/60/200 sessions: "+r.return_20d_pct+"% / "+r.return_60d_pct+"% / "+r.return_200d_pct+"%"+
    "\n60-session annualized volatility: "+r.volatility_60d_annualized_pct+"%; closing drawdown: "+r.drawdown_60d_pct+"%");
  return "Historical trend research — "+report.source+"\nGenerated "+report.generated_at+"\n\n"+lines.join("\n\n")+
    "\n\nPast performance is not a forecast. Different assets can have different risk, dates and currencies; this is not an investment recommendation.";
}
