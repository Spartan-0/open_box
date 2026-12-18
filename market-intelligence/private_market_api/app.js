"use strict";
const get = id => document.getElementById(id);
const set = (id, value) => { get(id).textContent = value; };
let timer, active = false, selected = "";
async function load(symbol) {
  if (active || !symbol) return;
  active = true;
  get("result").hidden = true;
  set("status", "Requesting IEX market data…");
  try {
    const response = await fetch("/api/quote?symbol=" + encodeURIComponent(symbol), {cache: "no-store", credentials: "same-origin"});
    const q = await response.json();
    if (!response.ok) throw new Error(q.message || "Market data is unavailable.");
    set("ticker", q.symbol);
    set("price", new Intl.NumberFormat("en-US", {style:"currency", currency:q.currency, maximumFractionDigits:4}).format(q.price));
    set("freshness", q.freshness === "recent_trade" ? "Recent trade" : "Stale trade");
    get("freshness").className = q.freshness === "recent_trade" ? "recent" : "stale";
    set("trade-time", q.trade_timestamp);
    set("age", q.age_seconds + " seconds at check");
    set("source", q.provider + " · " + q.feed + " only");
    set("retrieved", q.fetched_at);
    set("delivery", q.delivery === "cache" ? "Short-lived server cache" : "Provider request");
    set("status", "Last checked " + new Date(q.checked_at).toLocaleTimeString());
    get("result").hidden = false;
  } catch (error) {
    set("status", error.message || "Could not retrieve market data. No estimated quote shown.");
  } finally { active = false; }
}
get("search").addEventListener("submit", event => {
  event.preventDefault();
  selected = get("symbol").value.trim().toUpperCase();
  load(selected);
});
get("refresh").addEventListener("change", () => {
  clearInterval(timer);
  if (get("refresh").checked) timer = setInterval(() => {
    if (!document.hidden) load(selected);
  }, 15000);
});
