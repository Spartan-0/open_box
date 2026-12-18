import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import {validateGraph,neighbors,scenario,answerMarketQuestion,categorize,findCompanies,headlinesFor} from "./market_graph.mjs";
const g=validateGraph(JSON.parse(fs.readFileSync(new URL("./knowledge_graph.json",import.meta.url),"utf8")));
const when="2026-12-18T12:00:00Z";
test("documented links only after filing timestamp",()=>{
  assert.equal(neighbors(g,"NVDA",{asOf:"2026-02-25T21:42:18Z",illustrative:false}).length,0);
  assert.ok(neighbors(g,"NVDA",{asOf:when,illustrative:false}).some(x=>x.id==="TSM"));
});
test("direct and indirect links, no cycles",()=>{
  const s=scenario(g,{id:"NVDA",text:"CEO issue",asOf:when});
  assert.ok(s.paths.some(p=>p.degree===1&&p.target.id==="TSM"));
  assert.ok(s.paths.some(p=>p.degree===2&&p.target.id==="WAFER_INPUTS"&&p.evidence.includes("illustrative")));
  for(const p of s.paths)assert.equal(new Set(p.via).size,p.via.length);
});
test("supplier and customer directions",()=>{
  assert.equal(neighbors(g,"NVDA",{asOf:when}).find(x=>x.id==="TSM").direction,"upstream");
  assert.equal(neighbors(g,"TSM",{asOf:when}).find(x=>x.id==="NVDA").direction,"downstream");
});
test("leadership news is hypothetical; no unsupported prediction",()=>{
  const reply=answerMarketQuestion(g,"What if Nvidia CEO resigns?",{asOf:when});
  assert.match(reply,/hypothetical leadership/);
  assert.match(reply,/not.*confirmed financial exposure/i);
  assert.match(reply,/Raw material prices are separate/);
  assert.match(reply,/sec.gov/);
});
test("event categories and ticker matching",()=>{
  assert.ok(categorize("project win and supply disruption").includes("demand expansion"));
  assert.ok(categorize("project win and supply disruption").includes("supply disruption"));
  assert.equal(findCompanies(g,"music").some(x=>x.id==="MU"),false);
  assert.equal(findCompanies(g,"005930.KS")[0].id,"005930.KS");
});
test("original chatbot fallback and missing news",()=>{
  assert.equal(answerMarketQuestion(g,"Who created this?"),null);
  assert.match(answerMarketQuestion(g,"latest NVDA news",{asOf:when}),/no verified current headlines/);
});
test("news only for ticker, no future timestamps",()=>{
  const n={ticker:"NVDA",collected_at:when,articles:[{published_at:"2026-12-17T10:00:00Z"},{published_at:"2026-12-19T00:00:00Z"}]};
  assert.equal(headlinesFor(n,"NVDA").length,1);
  assert.equal(headlinesFor(n,"AMD").length,0);
});
test("invalid graph rejected",()=>assert.throws(()=>validateGraph({...g,edges:[{from:"nope",to:"NVDA"}]})));
import {validateTrendReport,answerTrendQuestion} from "./market_trends.mjs";
test("arbitrary ticker in imported trend report",()=>{
  const r=validateTrendReport({kind:"open-box-trend-research",schema_version:1,source:"demo",generated_at:when,rows:[{ticker:"XYZ",as_of:"2026-12-17",trend:"mixed alignment",return_20d_pct:1,return_60d_pct:0,return_200d_pct:2,volatility_60d_annualized_pct:12,drawdown_60d_pct:5}]});
  assert.match(answerTrendQuestion(r,"XYZ trend"),/XYZ/);
  assert.match(answerTrendQuestion(r,"AAPL trend"),/No matching ticker/);
  assert.equal(answerTrendQuestion(r,"Who created this?"),null);
  assert.equal(answerTrendQuestion(r,"XYZ supply chain"),null);
});
test("imported arbitrary ticker news remains timestamped, sourced and unverified",()=>{
  const r=validateTrendReport({kind:"open-box-trend-research",schema_version:1,source:"demo",generated_at:when,rows:[{ticker:"XYZ",as_of:"2026-12-17",trend:"mixed alignment",return_20d_pct:1,return_60d_pct:0,return_200d_pct:2,volatility_60d_annualized_pct:12,drawdown_60d_pct:5,news_context:{status:"available",collected_at:when,events:[{published_at:"2026-12-17T10:00:00Z",publisher:"Example",url:"https://example.com",tags:["contract or partnership"]}]}}]});
  const reply=answerTrendQuestion(r,"XYZ latest news");
  assert.match(reply,/contract or partnership/);
  assert.match(reply,/https:\/\/example.com/);
  assert.match(reply,/Not confirmed company events/);
});
