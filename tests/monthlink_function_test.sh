#!/bin/sh
# Runs the real month-link code in Node with a fake Stripe and database. Nothing leaves this machine.
set -e
D=$(cd "$(dirname "$0")/.." && pwd); O=$(mktemp -d); mkdir "$O/f"; cp -r "$D/supabase/functions/_shared" "$D/supabase/functions/month-link" "$O/f/"
cd "$O"; echo '{"type":"module"}' > package.json
sed -i "s#npm:stripe@17#../../stripe.mjs#;s#npm:@supabase/supabase-js@2#../../supa.mjs#" f/month-link/index.ts
cat > stripe.mjs <<'J'
export default class { static createFetchHttpClient(){} checkout={sessions:{list:async()=>{if(G.down)throw Error('down');return{data:G.s}},create:async(p,o)=>{G.made.push([p,o]);const x={id:'cs'+G.s.length,status:'open',payment_status:'unpaid',url:'https://checkout.stripe.com/'+G.s.length,amount_total:p.line_items[0].price_data.unit_amount,metadata:p.metadata};G.s.push(x);return x}}} }
J
cat > supa.mjs <<'J'
export const createClient=()=>({auth:{admin:{getUserById:async()=>({data:{user:{email:'m@x.com'}}})}},from:t=>{const q={select:()=>q,eq:()=>q,single:async()=>({data:{prices:{founder:10000}}}),maybeSingle:async()=>({data:{kind:'pct',pct:20,ends_on:null}}),upsert:async(r,o)=>{if(!G.p.some(x=>x.stripe_ref===r.stripe_ref))G.p.push(r);G.up=o;return{error:null}}};return q}});
J
cat > run.mjs <<'J'
import assert from 'node:assert';
const G=globalThis.G={s:[{id:'other',status:'complete',payment_status:'paid',metadata:{plan:'founder'}}],made:[],p:[]};
globalThis.Deno={env:{get:k=>k==='SITE_URL'?'https://s.app':'x'},serve:f=>G.h=f};console.error=()=>{};
const {LINKS}=await import('./f/_shared/monthlink.ts');const {decide}=await import('./f/_shared/logic.ts');
const L=LINKS['3ba3f5f43b92602683c19aee62a20342b084dd5971ddd33808d81a328879a547']={key:'k',user:'u',name:'n',cents:12998,until:'2999-01-01'};
await import('./f/month-link/index.ts');const t='a'.repeat(32),c=async b=>(await G.h(new Request('http://x',{method:'POST',body:JSON.stringify(b)}))).json();
assert.deepEqual(await c({t:'b'.repeat(32)}),{state:'bad'});assert.deepEqual(await c({}),{state:'bad'});
assert.deepEqual(await c({t,check:true}),{state:'unpaid'});assert.equal(G.made.length,0);
const a=await c({t});assert.match(a.url,/^https:\/\/checkout/);const [p,o]=G.made[0];
assert.equal(p.mode,'payment');assert.equal(p.line_items[0].price_data.unit_amount,12998);assert.ok(!p.line_items[0].price_data.recurring&&!p.subscription_data);assert.ok(o.idempotencyKey);
assert.equal((await c({t})).url,a.url);assert.equal(G.made.length,1);
assert.equal(decide({type:'checkout.session.completed',data:{object:{...G.s[1],payment_status:'paid'}}}).kind,'ignore');
G.s[1].status='complete';G.s[1].payment_status='paid';
for(let i=0;i<3;i++)assert.deepEqual(await c({t}),{state:'paid'});assert.equal(G.made.length,1);assert.equal(G.p.length,1);assert.equal(G.p[0].amount_cents,12998);assert.equal(G.p[0].stripe_ref,'cs1');
G.s.length=1;L.until='2020-01-01';assert.deepEqual(await c({t}),{state:'expired'});G.down=1;assert.deepEqual(await c({t}),{state:'error'});assert.equal(G.made.length,1);
console.log('month-link function: all passed');
J
node --experimental-strip-types --no-warnings run.mjs
