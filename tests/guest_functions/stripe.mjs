export default class Stripe{ static createFetchHttpClient(){} static createSubtleCryptoProvider(){}
 webhooks={constructEventAsync:async(raw)=>JSON.parse(raw)}; paymentIntents={retrieve:async()=>({latest_charge:{payment_method_details:{type:'card',card:{}}}})};
 subscriptions={retrieve:async()=>({items:{data:[{current_period_end:1800000000}]}})}; coupons={create:async()=>({id:'c'})};
 checkout={sessions:{create:async p=>{G.sessions.push(p);return{url:'https://stripe/x'}}}} }
const G=globalThis.G;
