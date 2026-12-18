// Shared, dependency-free graph and question engine for browser and Node.
// This is transparent qualitative research, not a calibrated price forecast.
export const version = "2.0";
const rule = [
  ["leadership", /\b(ceo|executive|leadership|resign|succession|health|legal issue)\b/i],
  ["legal/regulatory", /\b(lawsuit|litigation|investigation|regulat\w*|export restriction|tariff|ban)\b/i],
  ["demand expansion", /\b(new contract|contract win|project win|signed|partnership|expansion|new order|deal|contract)\b/i],
  ["demand contraction", /\b(cancel\w*|weak demand|order cut|reduced orders|layoff\w*)\b/i],
  ["supply disruption", /\b(shortage|outage|disrupt\w*|factory fire|production halt|supply constraint)\b/i],
  ["input-cost change", /\b(raw material\w*|input cost|materials?|silicon|cost increase|cost decrease|commodity|wafer cost)\b/i],
  ["earnings", /\b(earnings|guidance|quarterly|revenue|profit|margin)\b/i],
  ["product launch", /\b(product launch|launch\w*|new chip|new product)\b/i]
];
export function categorize(text="") {
  return rule.filter(([,re])=>re.test(text)).map(([name])=>name);
}
function escapeRegex(s){return s.replace(/[.*+?^${}()|[\]\\]/g,"\\$&");}
export function findCompanies(graph, text) {
  return graph.nodes.filter(node=>node.aliases.some(a=>new RegExp("(?:^|[^A-Za-z0-9])"+escapeRegex(a)+"(?:$|[^A-Za-z0-9])","i").test(text)));
}
export function validateGraph(graph){
  if(graph.schema_version!==1 || !Array.isArray(graph.nodes) || !Array.isArray(graph.edges))throw Error("Unknown graph schema");
  const ids=new Set(graph.nodes.map(n=>n.id));
  if(ids.size!==graph.nodes.length)throw Error("Duplicate node");
  for(const e of graph.edges){
    if(!ids.has(e.from)||!ids.has(e.to)||e.from===e.to)throw Error("Invalid relationship");
    if(!["supply","technology","competition"].includes(e.kind))throw Error("Unknown relationship");
    if(e.evidence==="documented"&&(!graph.sources[e.source]?.url||!Number.isFinite(Date.parse(graph.sources[e.source]?.available_from))))throw Error("Missing dated source");
    if(!["documented","illustrative"].includes(e.evidence))throw Error("Unknown evidence label");
  }
  return graph;
}
export function neighbors(graph,id,{asOf=new Date().toISOString(),illustrative=true}={}){
  const time=Date.parse(asOf);
  if(!Number.isFinite(time))throw Error("Invalid as-of time");
  return graph.edges.flatMap(e=>{
    if(e.from!==id&&e.to!==id)return [];
    if(e.evidence==="illustrative"&&!illustrative)return [];
    if(e.evidence==="documented"&&Date.parse(graph.sources[e.source].available_from)>time)return [];
    return [{...e,id:e.from===id?e.to:e.from,
      direction:e.kind==="competition"?"competitor":e.from===id?"downstream":"upstream",
      sourceInfo:e.source?graph.sources[e.source]:null}];
  });
}
function conditionalEffect(categories,direction,kind){
  if(kind==="competition")return "Possible substitution or share shift; only if customers change buying behavior.";
  if(categories.includes("leadership")||categories.includes("legal/regulatory"))return "Investigate whether investor uncertainty becomes an actual order, delivery or compliance change; otherwise operations may be unaffected.";
  if(categories.includes("input-cost change"))return direction==="downstream"?"Watch procurement cost and margin pass-through, inventory and contract terms.":"Watch renegotiation and input demand; not necessarily a unit-cost change.";
  if(categories.includes("demand contraction"))return direction==="upstream"?"Potential lower orders or deferred capacity; contract commitments may limit the impact.":"Potential availability or investment changes; verify volumes.";
  if(categories.includes("demand expansion")||categories.includes("product launch"))return direction==="upstream"?"Possible extra component or capacity demand if firm orders increase.":"Possible greater availability or adoption; verify actual deliveries and demand.";
  if(categories.includes("supply disruption"))return direction==="downstream"?"Potential delivery delay, capacity or input-cost pressure if alternatives are limited.":"Possible changes in procurement volumes; verify substitution and inventory.";
  return "Monitor order volume, pricing, capacity, contract exposure and actual announcements. Direction uncertain.";
}
export function scenario(graph,{id,text="",asOf=new Date().toISOString(),depth=2,illustrative=true}){
  validateGraph(graph);
  const root=graph.nodes.find(n=>n.id===id);
  if(!root)throw Error("Company is not represented in this graph");
  const categories=categorize(text);
  const paths=[];const queue=[{id,via:[id],steps:[]}];
  while(queue.length){
    const current=queue.shift();
    if(current.steps.length>=Math.min(2,Math.max(1,depth)))continue;
    for(const edge of neighbors(graph,current.id,{asOf,illustrative})){
      if(current.via.includes(edge.id))continue; // no cycles
      // Competitor paths end there: substitution is a separate hypothesis.
      if(current.steps.some(s=>s.kind==="competition"))continue;
      const steps=[...current.steps,edge];
      const via=[...current.via,edge.id];
      const node=graph.nodes.find(n=>n.id===edge.id);
      paths.push({target:node,via,steps,degree:steps.length,
        evidence:steps.every(s=>s.evidence==="documented")?"documented relationship, hypothetical effect":"includes illustrative relationship",
        effect:conditionalEffect(categories,edge.direction,edge.kind)});
      if(edge.kind!=="competition")queue.push({id:edge.id,via,steps});
    }
  }
  return {root,asOf,categories:categories.length?categories:["unclassified"],paths,
    caveat:"Scenario only, not evidence that an event occurred. Connections are not causal proof, price targets, probabilities or recommendations."};
}
export function headlinesFor(news,id){
  if(!news || news.ticker!==id)return [];
  return (news.articles||[]).filter(a=>a.published_at&&Date.parse(a.published_at)<=Date.parse(news.collected_at));
}
const MARKET=/\b(market|stocks?|trading|shares?|supply.chain|supplier\w*|portfolio simulation|chain reaction|upstream|downstream|material\w*|news|earnings|contract|risk|prediction|price|paper.trading|competitor\w*)\b/i;
export function answerMarketQuestion(graph,question,{news=null,asOf=new Date().toISOString()}={}){
  const q=question.trim().slice(0,250);
  const nodes=findCompanies(graph,q);
  if(!nodes.length&&!MARKET.test(q))return null; // existing website rules are preserved.
  if(!nodes.length)return "Market Lab (paper-only): the starter graph covers NVIDIA, TSMC, Samsung, Micron, SK Hynix, Foxconn, Wistron, Fabrinet and AMD, plus illustrative material/customer categories. Ask about one of these companies, a hypothetical event, or supply-chain dependencies. No live price forecast or real trading.";
  const n=nodes[0];
  const effect=categorize(q);
  if(/\b(news|headlines|latest|today|recent|current)\b/i.test(q)&&!effect.length){
    const articles=headlinesFor(news,n.id);
    if(!articles.length)return n.name+": no verified current headlines are loaded in this website chatbot. Run the repo's research workflow with a ticker to collect available recent news. News is not automatically imported into historical training. Source graph: "+graph.sources["nvda-2026-10k"].url;
    return n.name+" — collected "+news.collected_at+"; provider headlines are not independently verified:\n"+articles.slice(0,5).map(a=>a.published_at+" | "+a.headline+"\n"+a.url).join("\n")+"\nNo recommendation.";
  }
  const res=scenario(graph,{id:n.id,text:q,asOf});
  const direct=res.paths.filter(p=>p.degree===1);
  const indirect=res.paths.filter(p=>p.degree===2);
  const fmt=(p)=>p.target.name+" — "+p.steps.at(-1).direction+" ("+p.steps.at(-1).channel+"; "+(p.evidence.startsWith("includes")?"illustrative":"documented")+")"+(effect.length?"\n  "+p.effect:"");
  const out=[n.name+" — "+(effect.length?"hypothetical "+effect.join(" / ")+" scenario":"dependency research"),
    direct.length?"Direct connections:\n"+direct.map(fmt).join("\n"):"No direct relationship available at this as-of time.",
    indirect.length?"Indirect paths (possible, not confirmed financial exposure):\n"+indirect.slice(0,8).map(p=>p.via.map(id=>graph.nodes.find(n=>n.id===id).name).join(" → ")+(p.evidence.startsWith("includes")?" [illustrative]":"")).join("\n"):"",
    effect.includes("input-cost change")||effect.includes("leadership")?"Raw material prices are separate from stock prices; contracts, inventory, demand and supply determine actual cost changes.":"",
    "Source (relationship evidence, not event prediction): "+graph.sources["nvda-2026-10k"].url,
    "Paper research only. No verified live news, price target, causal certainty or investment recommendation."];
  return out.filter(Boolean).join("\n\n");
}
