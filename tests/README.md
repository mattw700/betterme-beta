# Test suites

Playwright (Python) scripts used to check the app. They load join/index.html (the app; the root index.html is the public homepage) from a local server on port 8773
(`cd` into the repo root, then `python3 -m http.server 8773`), strip the `<script>{ ... }</script>` wrapper so
globals are reachable, and mock all `*.supabase.co` calls. Some paths inside point at /home/claude/betterme-beta
and may need adjusting. Main suites: xall_test, phone_test, check, live_test, edit_live_test, settings_live_test,
demo_keep_test, waiver_lock_test, push_live_test, comments_test, mybook_test, boot_test.
Known flaky or stale: feature_test, edit_test, video_test.
