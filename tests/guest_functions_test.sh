#!/bin/sh
# Runs the real create-checkout and stripe-webhook code in Node with a fake Stripe, database and email service. Nothing leaves this machine.
set -e
D=$(cd "$(dirname "$0")/.." && pwd); O=$(mktemp -d)
cp -r "$D/supabase/functions/_shared" "$D/supabase/functions/stripe-webhook" "$D/supabase/functions/create-checkout" "$O/"
mkdir -p "$O/out/stub"; cp "$D/tests/guest_functions/stripe.mjs" "$D/tests/guest_functions/supa.mjs" "$O/out/stub/"; cp "$D/tests/guest_functions/run.mjs" "$O/"
cd "$O"; echo '{"type":"module"}' > package.json
sed -i "s#npm:stripe@17#../stub/stripe.mjs#;s#npm:@supabase/supabase-js@2#../stub/supa.mjs#" stripe-webhook/index.ts create-checkout/index.ts
tsc --target es2022 --module es2022 --moduleResolution bundler --skipLibCheck --noCheck --outDir out --rootDir . _shared/*.ts stripe-webhook/index.ts create-checkout/index.ts
find out -name '*.js' | xargs sed -i -E "s#(from '[^']*|from \"[^\"]*)\.ts#\1.js#"
node run.mjs
