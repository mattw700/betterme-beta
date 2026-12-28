#!/bin/sh
# Runs the real month-link code in Node with a fake Stripe and database. Nothing leaves this machine.
set -e
D=$(cd "$(dirname "$0")/.." && pwd); O=$(mktemp -d); mkdir "$O/f"; cp -r "$D/supabase/functions/_shared" "$D/supabase/functions/month-link" "$O/f/"
cd "$O"; echo '{"type":"module"}' > package.json
sed -i "s#npm:stripe@17#../../stripe.mjs#;s#npm:@supabase/supabase-js@2#../../supa.mjs#" f/month-link/index.ts
cat > stripe.mjs <<'J'
export default class { static createFetchHttpClient(){} checkout={sessions:{list:async()=>{if(G.down)throw Error('down');return{data:G.s}},create:async(p,o)=>{G.made.push([p,o]);const x={id:'cs'+G.s.length,status:'open',payment_status:'unpaid',url:'https://checkout.stripe.com/'+G.s.length,amount_total:p.line_items[0].price_data.unit_amount,metadata:p.metadata};G.s.push(x);return x},expire:async id=>{if(G.busy)throw Error('busy');G.s.find(z=>z.id===id).status='expired';G.exp=id}}};
 subscriptions={retrieve:async()=>({customer:{id:'cus',invoice_settings:{}},default_payment_method:G.nocard?null:'pm'})};
 paymentMethods={retrieve:async()=>({type:'link'})};
 paymentIntents={list:async()=>({data:G.pi}),create:async(p,o)=>{G.chg.push([p,o]);if(G.decline)throw{type:'StripeCardError',code:'card_declined',decline_code:'insufficient_funds',message:'no funds'};const x={id:'pi1',status:'succeeded',amount_received:p.amount,metadata:p.metadata};G.pi.push(x);return x}} }
J
cat > supa.mjs <<'J'
export const createClient=()=>({auth:{admin:{getUserById:async()=>({data:{user:{email:'m@x.com'}}})}},from:t=>{const q={select:()=>q,eq:()=>q,not:()=>q,order:()=>q,limit:()=>q,maybeSingle:async()=>({data:{stripe_subscription_id:'sub',name:'Pat Lee'}}),upsert:(r,o)=>({select:async()=>{const n=!G.p.some(x=>x.stripe_ref===r.stripe_ref);if(n)G.p.push(r);return{data:n?[{id:1}]:[],error:null}}})};return q}});
J
cat > run.mjs <<'J'
import assert from 'node:assert';
const G=globalThis.G={s:[{id:'other',status:'complete',payment_status:'paid',metadata:{plan:'founder'}}],made:[],p:[],pi:[],chg:[],mail:[]};globalThis.fetch=async(u,o)=>{G.mail.push(JSON.parse(o.body));return{ok:true}};
globalThis.Deno={env:{get:k=>k==='SITE_URL'?'https://s.app':k==='COACH_NOTICE_TO'?'coach@x.com':'x'},serve:f=>G.h=f};console.error=()=>{};
const {LINKS}=await import('./f/_shared/monthlink.ts');const {decide}=await import('./f/_shared/logic.ts');
const L=LINKS['3ba3f5f43b92602683c19aee62a20342b084dd5971ddd33808d81a328879a547']={key:'k',user:'u',name:'n',cents:12998,until:'2999-01-01',charge:'5bdbd1b2e2d3a8c1'};
await import('./f/month-link/index.ts');const t='a'.repeat(32),c=async b=>(await G.h(new Request('http://x',{method:'POST',body:JSON.stringify(b)}))).json();
assert.deepEqual(await c({t:'b'.repeat(32)}),{state:'bad'});assert.deepEqual(await c({}),{state:'bad'});
assert.deepEqual(await c({t,check:true}),{state:'unpaid'});assert.equal(G.made.length,0);
const a=await c({t});assert.match(a.url,/^https:\/\/checkout/);const [p,o]=G.made[0];
assert.equal(p.mode,'payment');assert.equal(p.line_items[0].price_data.unit_amount,12998);assert.ok(!p.line_items[0].price_data.recurring&&!p.subscription_data);assert.ok(o.idempotencyKey);
assert.equal((await c({t})).url,a.url);assert.equal(G.made.length,1);
assert.equal(decide({type:'checkout.session.completed',data:{object:{...G.s[1],payment_status:'paid'}}}).kind,'ignore');
G.s[1].status='complete';G.s[1].payment_status='paid';
for(let i=0;i<3;i++)assert.deepEqual(await c({t}),{state:'paid'});assert.equal(G.made.length,1);assert.equal(G.p.length,1);assert.equal(G.p[0].amount_cents,12998);assert.equal(G.p[0].stripe_ref,'cs1');assert.deepEqual(G.mail.map(m=>m.to[0]),['coach@x.com','m@x.com']);assert.ok(G.mail.every(m=>m.html.includes('$129.98')));G.mail.length=0;
G.s.length=1;L.until='2020-01-01';assert.deepEqual(await c({t}),{state:'expired'});G.down=1;assert.deepEqual(await c({t}),{state:'error'});assert.equal(G.made.length,1);
// charging the saved card
G.down=0;L.until='2999-01-01';G.s.length=1;G.p.length=0;const code='c'.repeat(32);
L.charge=[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(code)))].map(b=>b.toString(16).padStart(2,'0')).join('');
assert.deepEqual(await c({t,charge:t}),{state:'bad'});assert.deepEqual(await c({t,charge:''}),{state:'bad'});assert.deepEqual(await c({t,charge:true}),{state:'bad'});assert.equal(G.chg.length,0);
await c({t});G.busy=1;assert.deepEqual(await c({t,charge:code}),{state:'error'});assert.equal(G.chg.length,0);G.busy=0;
G.nocard=1;assert.deepEqual(await c({t,charge:code}),{state:'nocard'});G.nocard=0;
G.decline=1;assert.deepEqual(await c({t,charge:code}),{state:'failed',why:'insufficient_funds',detail:'no funds'});assert.equal(G.p.length,0);G.decline=0;G.chg.length=0;
assert.match((await c({t})).url,/checkout/);
assert.deepEqual(await c({t,charge:code}),{state:'paid',now:true});assert.equal(G.s.filter(x=>x.status==='open').length,0);
const [cp,co]=G.chg[0];assert.equal(cp.amount,12998);assert.equal(cp.customer,'cus');assert.equal(cp.payment_method,'pm');assert.deepEqual(cp.payment_method_types,['link']);assert.ok(cp.off_session&&cp.confirm&&co.idempotencyKey);
const made=G.made.length;assert.deepEqual(await c({t,charge:code}),{state:'paid'});assert.deepEqual(await c({t}),{state:'paid'});assert.equal(G.chg.length,1);assert.equal(G.made.length,made);assert.equal(G.p.length,1);assert.equal(G.p[0].stripe_ref,'pi1');assert.deepEqual(G.mail.map(m=>m.to[0]),['coach@x.com','m@x.com']);
G.pi.length=0;G.s.push({id:'x',status:'complete',payment_status:'paid',amount_total:12998,metadata:{month_link:'k'}});assert.deepEqual(await c({t,charge:code}),{state:'paid'});assert.equal(G.chg.length,1);
console.log('month-link function: all passed');
J
node --experimental-strip-types --no-warnings run.mjs
