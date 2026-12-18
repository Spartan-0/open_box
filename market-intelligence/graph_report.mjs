import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {validateGraph, scenario, categorize, headlinesFor} from "./market_graph.mjs";
const dir=path.dirname(fileURLToPath(import.meta.url));
const graph=validateGraph(JSON.parse(fs.readFileSync(path.join(dir,"knowledge_graph.json"),"utf8")));
const [ticker="NVDA",newsPath="",out="output/run"]=process.argv.slice(2);
let news=null;
if(newsPath&&fs.existsSync(newsPath))news=JSON.parse(fs.readFileSync(newsPath,"utf8"));
const root=graph.nodes.find(n=>n.id===ticker.toUpperCase());
const rows=headlinesFor(news,ticker.toUpperCase()).map(a=>({published_at:a.published_at,publisher:a.publisher,url:a.url,categories:categorize(a.headline)}));
const scenarios=root?[
  scenario(graph,{id:root.id,text:"hypothetical executive succession issue"}),
  scenario(graph,{id:root.id,text:"hypothetical new contract and demand expansion"}),
  scenario(graph,{id:root.id,text:"hypothetical supply disruption and raw material cost increase"})
]:[];
const lines=["# Company dependency and event research","",
  "Graph relationships are dated and sourced; all scenario effects are hypothetical. No live recommendation or price forecast.","",
  "Selected research ticker: "+ticker.toUpperCase(),"",
  root?"Direct and indirect dependencies:":"Ticker not in the limited starter graph; no dependency estimates will be invented.",""];
for(const res of scenarios){
  lines.push("## Hypothetical event: "+res.categories.join(" / "),"");
  for(const p of res.paths)lines.push("- "+p.via.join(" → ")+" ("+p.evidence+"): "+p.effect);
  lines.push("");
}
lines.push("## Recent headline context","",
  news?"Provider status: "+news.status+"; collected "+news.collected_at+".":"Demo: no live news was fetched.","",
  rows.length?rows.map(a=>"- "+a.published_at+" | "+a.publisher+" | "+a.categories.join(", ")+" | "+a.url).join("\n"):"No eligible recent headlines.","",
  "Headline categories are keyword tags, not verified company facts or causal predictions. Recent metadata is not used in the historical price model. The graph is a dated starter map; relationship size, contract prices, actual event timing, and quantitative exposure are unknown.","",
  "Relationship source: "+graph.sources["nvda-2026-10k"].url);
fs.mkdirSync(out,{recursive:true});
fs.writeFileSync(path.join(out,"graph_report.md"),lines.join("\n")+"\n");
fs.writeFileSync(path.join(out,"graph_results.json"),JSON.stringify({ticker,scenarios,newsStatus:news?.status??"demo",recentHeadlines:rows},null,2)+"\n");
console.log("Graph scenario report created. Only scenario summaries are public in the demo.");
