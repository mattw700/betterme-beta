LOGO = '/_blob/35ac4552e03f804cb6dc3a2bf848685c'
AC, BTN, CARD, LINE, GR, BG = '#E6373C', '#D12E34', '#151517', '#26262A', '#A8A8AD', '#0B0B0C'
H = "font-family:Rajdhani,Inter,sans-serif"

def svg(inner, size=22):
    return ('<svg width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % (size, size, inner))

IC = {
 'home': '<path d="M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
 'cal': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
 'pass': '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
 'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
 'play': '<rect x="2" y="5" width="20" height="14" rx="4"/><path d="M10 9l5 3-5 3z" fill="currentColor"/>',
 'bell': '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 8 3 8H3s3-1 3-8"/><path d="M10 21a2 2 0 0 0 4 0"/>',
}

def tabbar(active):
    items = [('home', 'Home'), ('cal', 'Classes'), ('pass', 'Pass'), ('play', 'Videos'), ('user', 'Profile')]
    out = ''
    for i, (k, l) in enumerate(items):
        c, w = (AC, ';font-weight:600') if i == active else (GR, '')
        out += '<div style="display:flex;flex-direction:column;align-items:center;gap:4px;color:%s;font-size:11px%s">%s%s</div>' % (c, w, svg(IC[k]), l)
    return '<div style="height:72px;border-top:1px solid #232326;display:flex;justify-content:space-around;align-items:center;background:%s">%s</div>' % (BG, out)

def phone(inner):
    return ('<div style="width:390px;height:800px;box-sizing:border-box;border-radius:44px;background:%s;border:1px solid #2E2E32;overflow:hidden;display:flex;flex-direction:column">%s</div>' % (BG, inner))

def head(sub, title, extra=''):
    return ('<div style="padding:26px 20px 0;display:flex;justify-content:space-between;align-items:flex-end"><div><div style="font-size:14px;color:%s">%s</div>'
            '<h2 style="margin:2px 0 0;%s;font-size:36px;line-height:1.05;font-weight:700;text-transform:uppercase">%s</h2></div>%s</div>' % (GR, sub, H, title, extra))

def label(t):
    return '<div style="padding:16px 20px 8px;font-size:12px;color:%s;font-weight:600;letter-spacing:.12em">%s</div>' % (GR, t)

# ---- Shop ----
shop = head('Memberships and class packages', 'Shop')
shop += ('<div style="margin:16px 20px 0;border-radius:22px;background:%s;border:1px solid %s;padding:18px;display:flex;flex-direction:column;gap:6px">'
         '<span style="align-self:flex-start;background:%s;color:%s;font-size:12px;font-weight:600;padding:4px 10px;border-radius:12px;letter-spacing:.06em">MEMBERSHIP</span>'
         '<div style="%s;font-size:28px;font-weight:700;margin-top:6px">Founder Membership</div>'
         '<div style="display:flex;align-items:baseline;gap:6px"><span style="%s;font-size:40px;font-weight:700;line-height:1">$149.99</span><span style="font-size:14px;color:%s">/month</span></div>'
         '<div style="font-size:13px;color:%s">Unlimited classes, Monday to Friday</div>'
         '<a href="#" style="margin-top:10px;height:46px;border-radius:14px;background:%s;color:#fff;font-size:15px;font-weight:600;display:flex;align-items:center;justify-content:center;text-decoration:none">Join</a></div>'
         % (CARD, AC, AC, BG, H, H, GR, GR, BTN))
shop += label('PACKAGES') .replace('padding:16px 20px 8px', 'padding:14px 20px 8px')
shop += '<div style="padding:0 20px;display:flex;flex-direction:column;gap:8px">'
for t, d, pr in [('5 Day Intro Trial', '5 consecutive days of workouts', '$19.99'),
                 ('8 Class Package', '8 classes, use within the month', '$99'),
                 ('12 Class Package', '12 classes, valid for one month', '$165')]:
    shop += ('<div style="height:68px;border-radius:18px;background:%s;border:1px solid %s;display:flex;align-items:center;gap:12px;padding:0 16px"><div style="flex:1"><div style="font-size:15px;font-weight:600">%s</div>'
             '<div style="font-size:12px;color:%s;margin-top:2px">%s</div></div><div style="%s;font-size:24px;font-weight:700">%s</div>'
             '<a href="#" style="height:34px;padding:0 14px;border-radius:17px;border:1px solid %s;color:%s;font-size:13px;font-weight:600;display:flex;align-items:center;text-decoration:none">Buy</a></div>'
             % (CARD, LINE, t, GR, d, H, pr, AC, AC))
shop += '</div><div style="flex:1"></div>' + tabbar(2)

# ---- Checkout ----
co = head('Almost done', 'Checkout')
co += ('<div style="margin:16px 20px 0;border-radius:22px;background:%s;border:1px solid %s;padding:18px;display:flex;flex-direction:column;gap:12px">'
       '<div style="display:flex;justify-content:space-between;align-items:center"><div><div style="font-size:16px;font-weight:600">8 Class Package</div><div style="font-size:12px;color:%s;margin-top:2px">8 classes, use within the month</div></div>'
       '<div style="%s;font-size:24px;font-weight:700">$99.00</div></div><div style="height:1px;background:%s"></div>'
       '<div style="display:flex;justify-content:space-between;font-size:15px"><span style="color:%s">Total</span><span style="%s;font-size:24px;font-weight:700;color:%s">$99.00</span></div></div>'
       % (CARD, LINE, GR, H, LINE, GR, H, AC))
co += label('PAY WITH')
co += ('<div style="padding:0 20px;display:flex;flex-direction:column;gap:10px">'
       '<a href="#" style="height:54px;border-radius:16px;background:#fff;color:#000;font-size:17px;font-weight:600;display:flex;align-items:center;justify-content:center;text-decoration:none">Apple Pay</a>'
       '<a href="#" style="height:54px;border-radius:16px;background:%s;border:1.5px solid %s;color:#fff;font-size:16px;font-weight:600;display:flex;align-items:center;justify-content:center;text-decoration:none">Cash App Pay</a>'
       '<a href="#" style="height:54px;border-radius:16px;border:1px solid #3A3A3F;color:#fff;font-size:16px;font-weight:500;display:flex;align-items:center;justify-content:center;text-decoration:none">Debit or credit card</a></div>' % (BG, AC))
co += ('<div style="margin:16px 20px 0;font-size:13px;line-height:1.45;color:%s">No late fees. Cancel any booking and Coach Kwan is notified right away.</div>' % GR)
co += ('<div style="flex:1"></div><div style="margin:0 20px 22px;border-radius:14px;background:#1A1A1C;border:1px dashed #4A4A50;padding:12px 14px;font-size:12px;line-height:1.45;color:%s">'
       'Placeholder: the payment partner has not been chosen yet, so these buttons are examples only.</div>' % GR)

# ---- Reminders ----
def toggle(on):
    bg, pos = (AC, 'flex-end') if on else ('#3A3A3F', 'flex-start')
    return ('<div style="width:46px;height:28px;border-radius:14px;background:%s;padding:3px;box-sizing:border-box;display:flex;justify-content:%s;flex-shrink:0"><div style="width:22px;height:22px;border-radius:11px;background:#fff"></div></div>' % (bg, pos))

rm = head('Notifications', 'Reminders')
rm += ('<div style="margin:16px 20px 0;border-radius:20px;background:#1E1E21;border:1px solid #2E2E32;padding:14px 16px;display:flex;gap:12px;align-items:flex-start">'
       '<img src="%s" alt="BetterMe logo" style="height:30px;width:auto;flex-shrink:0">'
       '<div style="flex:1"><div style="display:flex;justify-content:space-between;font-size:12px;color:%s"><span>BetterMe Fitness</span><span>now</span></div>'
       '<div style="font-size:14px;font-weight:600;margin-top:2px">Class starts at 6:00 AM</div><div style="font-size:13px;color:%s;margin-top:2px">Strength &amp; Conditioning with Coach Kwan. See you there, Jordan.</div></div></div>' % (LOGO, GR, GR))
rm += label('FOR CLIENTS')
rm += '<div style="padding:0 20px;display:flex;flex-direction:column">'
for t, d, on in [('Class reminder', 'About 2 hours before your class starts', True), ('Booking confirmation', 'When you book or cancel', True),
                 ('Low on classes', 'When your package is almost used', True), ('Membership renewal', 'A few days before it renews', False)]:
    rm += ('<div style="height:64px;border-bottom:1px solid #202023;display:flex;align-items:center;gap:12px"><div style="flex:1"><div style="font-size:15px;font-weight:600">%s</div><div style="font-size:12px;color:%s;margin-top:2px">%s</div></div>%s</div>' % (t, GR, d, toggle(on)))
rm += '</div>' + label('FOR COACH KWAN')
rm += '<div style="padding:0 20px;display:flex;flex-direction:column">'
for t, d in [('New booking', 'When a client books a class'), ('Cancellation', 'When a client cancels, with the open spot')]:
    rm += ('<div style="height:64px;border-bottom:1px solid #202023;display:flex;align-items:center;gap:12px"><div style="flex:1"><div style="font-size:15px;font-weight:600">%s</div><div style="font-size:12px;color:%s;margin-top:2px">%s</div></div>%s</div>' % (t, GR, d, toggle(True)))
rm += ('</div><div style="flex:1"></div><div style="margin:0 20px 22px;border-radius:14px;background:#1A1A1C;border:1px dashed #4A4A50;padding:12px 14px;font-size:12px;line-height:1.45;color:%s">'
       'Placeholder: how reminders are delivered (push, email or text) is still to be decided.</div>' % GR)

page = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Command Shop Checkout Reminders</title>
<script src="./support.js"></script>
</head>
<body>
<x-dc>
<helmet>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Rajdhani:wght@600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
body{margin:0}
</style>
</helmet>
<div style="width:1340px;height:900px;box-sizing:border-box;background:#161617;padding:24px 45px;display:flex;flex-direction:column;gap:16px;font-family:Inter,system-ui,sans-serif;color:#fff">
<h1 style="margin:0;font-family:Rajdhani,Inter,sans-serif;font-size:26px;font-weight:700;letter-spacing:.06em;color:#fff;text-transform:uppercase">Command &middot; Shop, checkout and reminders <span style="color:#A8A8AD;font-weight:600;font-size:16px;letter-spacing:.02em;text-transform:none">Real prices from the current Vagaro page; payments and reminders are placeholders</span></h1>
<div style="display:flex;gap:40px">
%s
%s
%s
</div>
</div>
</x-dc>
<script type="text/x-dc" data-dc-script data-props='{"$preview":{"width":1340,"height":900}}'>
class Component extends DCLogic {
renderVals() {
return {};
}
}
</script>
</body>
</html>
''' % (phone(shop), phone(co), phone(rm))
open('/home/claude/work/project/Shop.dc.html', 'w').write(page)
print(len(page))
