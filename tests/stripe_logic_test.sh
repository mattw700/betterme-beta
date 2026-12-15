#!/bin/sh
# Compiles supabase/functions/_shared/logic.ts with tsc and runs the checkout/webhook rule tests (no Deno needed).
set -e
D=$(cd "$(dirname "$0")/.." && pwd); O=$(mktemp -d)
tsc --target es2022 --module es2022 --outDir "$O" --skipLibCheck "$D/supabase/functions/_shared/logic.ts"
sed "s#'../../tmp_logic/logic.js'#'./logic.js'#" "$D/tests/stripe_logic_test.mjs" > "$O/t.mjs"
echo '{"type":"module"}' > "$O/package.json"
node "$O/t.mjs"
