import test from "node:test";
import assert from "node:assert/strict";
import {dateISO,num,selectQuote,resolveTaiwan,answerTWSE,TWSE_PRICE,TWSE_VALUE,TWSE_CACHE,TWSE_SEED} from "./twse_market.mjs";
const prices=[{Date:"1151217",Code:"3231",Name:"TEST",ClosingPrice:"144.00",MonthlyAveragePrice:"154.96"}];
const values=[{Date:"1151217",Code:"3231",PEratio:"9.68",PBratio:"1.85",DividendYield:"3.82"}];
test("ROC dates and strict parsing",()=>{assert.equal(dateISO("1151217"),"2026-12-17");assert.equal(dateISO("1150231"),null);assert.equal(num(""),null);assert.equal(num("1,234.50"),1234.5);assert.equal(num("--"),null)});
test("Wistron and arbitrary TWSE ticker routing",()=>{assert.equal(resolveTaiwan("Should I buy stock for wistron").code,"3231");assert.equal(resolveTaiwan("0050.TW").code,"0050");assert.equal(resolveTaiwan("Who supplies Nvidia?"),null)});
test("valuation from different date withheld",()=>{assert.equal(selectQuote(prices,[{...values[0],Date:"1151216"}],"3231").pe,null)});
test("direct API response contains dates and no buy signal",async()=>{const get=async u=>u===TWSE_PRICE?prices:values;const r=await answerTWSE("Should I buy stock for Wistron",{get});assert.match(r,/144\.00/);assert.match(r,/2026-12-17/);assert.match(r,/not a buy signal/);assert.match(r,/not live intraday/)});
test("cache fallback and failure",async()=>{const get=async u=>{if(u!==TWSE_CACHE)throw Error();return {kind:"twse-open-data-snapshot",prices,valuations:values,collected_at:"2026-12-18T00:00:00Z"}};assert.match(await answerTWSE("3231.TW quote",{get}),/cached exchange snapshot/);assert.match(await answerTWSE("3231.TW quote",{get:async()=>{throw Error()}}),/could not be retrieved/)});

test("dated same-origin bootstrap fallback is explicit",async()=>{const get=async u=>{if(u!==TWSE_SEED)throw Error();return {kind:"twse-open-data-snapshot",prices,valuations:values,collected_at:"2026-12-18T00:00:00Z"}};assert.match(await answerTWSE("3231.TW quote",{get}),/may be stale/)});
