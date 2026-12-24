const G=globalThis.G={sessions:[],created:[],rpc:[],refs:new Set(),mail:[],t:{profiles:[{id:'u-old',name:'Old',email:'Old@x.com',phone:'555'}],imported_members:[{email:'imp@x.com'}],plans:[],member_discounts:[],business_settings:[{id:1,prices:{founder:9900,trial:1999,dropin:2500,pack8:9999,pack12:16500},rules:{trialOnce:true},legal:{waiver:'1',terms:'1'}}]}};
globalThis.Deno={env:{get:k=>({RESEND_API_KEY:'k',SITE_URL:'https://s.app',SUPABASE_ANON_KEY:'anon'})[k]||(k.startsWith('COACH')||k==='WELCOME_FROM'?undefined:'x')},serve:f=>G.h=f};
globalThis.fetch=async(u,o)=>{G.mail.push(JSON.parse(o.body));return{ok:true}};console.error=()=>{};
let bad=0;const t=(n,c,e)=>{console.log(c?'PASS':'FAIL',n,c?'':JSON.stringify(e));if(!c)bad++};
await import('./out/stripe-webhook/index.js');const wh=G.h;await import('./out/create-checkout/index.js');const cc=G.h;
const ev=(id,email,o={})=>new Request('http://x',{method:'POST',headers:{'Stripe-Signature':'s'},body:JSON.stringify({type:'checkout.session.completed',data:{object:{id,mode:'payment',payment_status:'paid',metadata:{plan:'pack8',guest_email:email},customer_details:{name:'Pat Lee',phone:'+15125550123',email},payment_intent:'pi',amount_total:9999,...o}}})});
let r=await wh(ev('s1','new@x.com')),p=G.t.profiles.find(x=>x.email==='new@x.com');
t('new visitor: account, name, phone',r.status===200&&p?.name==='Pat Lee'&&p.phone==='+15125550123',p);
t('plan granted to new account',G.rpc.some(x=>x[0]==='grant_plan'&&x[1].p_user===p.id&&x[1].p_plan==='pack8'),G.rpc);
t('member mail says how to sign in, coach mailed',G.mail.length===2&&G.mail.some(m=>m.to[0]==='new@x.com'&&/6-digit code/.test(m.html)),G.mail.map(m=>m.to));
let n=G.mail.length;r=await wh(ev('s1','new@x.com'));t('Stripe repeat: no 2nd account or mail',r.status===200&&G.created.length===1&&G.mail.length===n);
r=await wh(ev('s2','old@x.com'));t('existing email: same account, phone kept, no new-account text',!/6-digit code/.test(G.mail.at(-1).html)&&G.created.length===1&&G.t.profiles[0].phone==='555'&&G.rpc.at(-1)[1].p_user==='u-old');
G.createFail=true;n=G.mail.length;r=await wh(ev('s3','fail@x.com'));t('create fails: 500 + Kwan mailed',r.status===500&&G.mail.length===n+1);
G.createFail=false;r=await wh(ev('s3','fail@x.com'));t('retry recovers',r.status===200&&G.t.profiles.some(x=>x.email==='fail@x.com'));
G.grantFail=true;r=await wh(ev('s4','g@x.com'));G.grantFail=false;const s4=r.status;n=G.mail.length;r=await wh(ev('s4','g@x.com'));t('grant fails then retry: one account',s4===500&&r.status===200&&G.t.profiles.filter(x=>x.email==='g@x.com').length===1);
t('retry mail still explains sign-in',G.mail.slice(n).some(m=>m.to[0]==='g@x.com'&&/6-digit code/.test(m.html)));
r=await wh(ev('s5','sub@x.com',{mode:'subscription',subscription:'sub_1',payment_intent:null,metadata:{plan:'founder',guest_email:'sub@x.com'}}));t('founder monthly',r.status===200&&G.rpc.at(-1)[1].p_sub==='sub_1'&&!!G.rpc.at(-1)[1].p_ends_on,G.rpc.at(-1));
const c=async(b,h={})=>{const r=await cc(new Request('http://x',{method:'POST',headers:h,body:JSON.stringify(b)}));return[r.status,await r.json()]};
for(const pl of ['founder','trial','dropin','pack8','pack12']){const x=await c({plan:pl,guest:{email:'z@x.com'}});t('checkout guest '+pl,x[0]===200&&x[1].url,x)}
G.promo={ok:true,id:'p1',code:'TEN',percent_off:10,amount_off_cents:null,credits_off:null,months:1};
let q=await c({plan:'pack8',promo:'ten',guest:{email:'z@x.com'}}),se=G.sessions.at(-1);t('visitor promo: 10% off the pack, code remembered',q[0]===200&&se.line_items[0].price_data.unit_amount===8999&&se.metadata.promo_id==='p1'&&se.metadata.guest_email==='z@x.com',[q,se]);
q=await c({plan:'founder',promo:'ten',guest:{email:'z@x.com'}});se=G.sessions.at(-1);t('visitor promo on monthly: Stripe coupon, no allow_promotion_codes',q[0]===200&&se.discounts?.[0]?.coupon==='c'&&!('allow_promotion_codes' in se),[q,se]);
r=await wh(ev('s6','promo@x.com',{metadata:{plan:'pack8',guest_email:'promo@x.com',promo_id:'p1',promo_code:'TEN'}}));t('paid with promo: use counted for the new account',r.status===200&&G.rpc.some(z=>z[0]==='record_promo_use'&&z[1].p_promo==='p1'&&z[1].p_user===G.t.profiles.find(y=>y.email==='promo@x.com').id));
G.promo={...G.promo,percent_off:null,credits_off:2};q=await c({plan:'dropin',promo:'FREE',guest:{email:'z@x.com'}});t('free-class code explained',q[0]===400&&/Redeem/.test(q[1].error),q);
G.promo={ok:false,error:'That code has expired.'};n=G.sessions.length;q=await c({plan:'dropin',promo:'OLD',guest:{email:'z@x.com'}});t('bad code: message, no checkout',q[0]===400&&q[1].error==='That code has expired.'&&G.sessions.length===n,q);
let x=await c({plan:'trial',guest:{email:'OLD@x.com'}});t('member email -> sign in',x[0]===409&&x[1].signin,x);x=await c({plan:'founder',guest:{email:'imp@x.com'}});t('imported email -> sign in',x[0]===409,x);
x=await c({plan:'dropin'},{Authorization:'Bearer good'});t('signed-in buy unchanged',x[0]===200&&G.sessions.at(-1).metadata.user_id==='u-old'&&!G.sessions.at(-1).phone_number_collection,x);
process.exit(bad?1:0)
