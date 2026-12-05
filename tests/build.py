import re, sys
W = '/home/claude/work/project/'
LOGO_NEW = '/_blob/35ac4552e03f804cb6dc3a2bf848685c'
LOGO_OLD = '/_blob/41d4b030da1399e195eb4f0f8e31268a'

def svg(inner, size=22, extra=''):
    return ('<svg width="%d" height="%d" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"%s>%s</svg>' % (size, size, extra, inner))

IC = {
 'home': '<path d="M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z"/>',
 'cal': '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
 'pass': '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
 'user': '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
 'play': '<rect x="2" y="5" width="20" height="14" rx="4"/><path d="M10 9l5 3-5 3z" fill="currentColor"/>',
 'ig': '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/>',
 'fb': '<path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z"/>',
 'yt': '<rect x="2" y="5" width="20" height="14" rx="4"/><path d="M10 9l5 3-5 3z" fill="currentColor"/>',
}

def tab(icon, label, active, accent='#EE3428', gray='#A8A8AD'):
    c = accent if active else gray
    w = ';font-weight:600' if active else ''
    return ('<div style="display:flex;flex-direction:column;align-items:center;gap:4px;color:%s;font-size:11px%s">%s%s</div>'
            % (c, w, svg(IC[icon]), label))

def tabbar(labels, active, border='#222', bg=''):
    keys = ['home', 'cal', 'pass', 'play', 'user']
    items = ''.join(tab(k, l, i == active) for i, (k, l) in enumerate(zip(keys, labels)))
    return ('<div style="height:72px;border-top:1px solid %s;display:flex;justify-content:space-around;align-items:center%s">%s</div>'
            % (border, bg, items))

def playbtn(size=44, fill='#EE3428', tri='#0B0B0C'):
    s = size
    return ('<svg width="%d" height="%d" viewBox="0 0 44 44" aria-hidden="true"><circle cx="22" cy="22" r="22" fill="%s"/>'
            '<path d="M18 14l12 8-12 8z" fill="%s"/></svg>' % (s, s, fill, tri))

VIDS = [('Full Body Strength', '32 min', 'Strength'), ('HIIT Burner', '24 min', 'HIIT'),
        ('Mobility Reset', '18 min', 'Mobility'), ('Core Finisher', '12 min', 'Core')]

def phone(bg, inner, border='#2E2E32'):
    return ('<!-- VIDEOS -->\n<div style="width:390px;height:800px;box-sizing:border-box;border-radius:44px;background:%s;'
            'border:1px solid %s;overflow:hidden;display:flex;flex-direction:column">%s</div>\n' % (bg, border, inner))

SOC = [('ig', 'Instagram'), ('fb', 'Facebook'), ('yt', 'YouTube')]

# ---------- D1 Command ----------
def d1():
    card, line, gray = '#151517', '#26262A', '#A8A8AD'
    H = "font-family:Rajdhani,Inter,sans-serif"
    out = ('<div style="padding:26px 20px 0"><div style="font-size:14px;color:%s">From the BetterMe YouTube channel</div>'
           '<h2 style="margin:2px 0 0;%s;font-size:36px;line-height:1.05;font-weight:700;text-transform:uppercase">Workouts</h2></div>' % (gray, H))
    out += ('<div style="margin:14px 20px 0;border-radius:22px;background:%s;border:1px solid %s;overflow:hidden">'
            '<div style="height:158px;background:#1D1D20;display:flex;align-items:center;justify-content:center;position:relative">%s'
            '<span style="position:absolute;right:12px;bottom:10px;background:#0B0B0C;font-size:12px;font-weight:600;padding:3px 8px;border-radius:8px">32:00</span></div>'
            '<div style="padding:12px 16px 14px"><div style="font-size:12px;color:#EE3428;font-weight:600;letter-spacing:.1em">NEW</div>'
            '<div style="%s;font-size:24px;font-weight:700">Full Body Strength</div></div></div>' % (card, line, playbtn(52), H))
    out += '<div style="padding:16px 20px 8px;font-size:12px;color:%s;font-weight:600;letter-spacing:.12em">FOLLOW</div>' % gray
    out += '<div style="padding:0 20px;display:flex;gap:10px">'
    for k, l in SOC:
        out += ('<a href="#" style="flex:1;height:62px;border-radius:16px;background:%s;border:1px solid %s;color:#fff;text-decoration:none;'
                'display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:12px;font-weight:500">%s%s</a>'
                % (card, line, svg(IC[k], 22), l))
    out += '</div>'
    out += '<div style="padding:16px 20px 8px;font-size:12px;color:%s;font-weight:600;letter-spacing:.12em">LATEST</div>' % gray
    out += '<div style="padding:0 20px;display:flex;flex-direction:column;gap:8px">'
    for t, d, c in VIDS[1:]:
        out += ('<div style="display:flex;align-items:center;gap:12px"><div style="width:104px;height:58px;border-radius:12px;background:#1D1D20;display:flex;align-items:center;justify-content:center;flex-shrink:0">%s</div>'
                '<div style="flex:1"><div style="font-size:15px;font-weight:600">%s</div><div style="font-size:12px;color:%s;margin-top:2px">%s &middot; %s</div></div></div>'
                % (playbtn(26), t, gray, c, d))
    out += '</div><div style="flex:1"></div>'
    out += tabbar(['Home', 'Classes', 'Pass', 'Videos', 'Profile'], 3, '#232326', ';background:#0B0B0C')
    return phone('#0B0B0C', out)

# ---------- D2 Schedule ----------
def d2():
    H = "font-family:'Space Grotesk',Inter,sans-serif"
    card = '#141414'
    out = ('<div style="padding:28px 20px 0;display:flex;align-items:flex-end;justify-content:space-between">'
           '<h2 style="margin:0;%s;font-size:32px;font-weight:700;line-height:1">Videos</h2>'
           '<img src="%s" alt="BetterMe logo" style="height:36px;width:auto"></div>' % (H, LOGO_NEW))
    out += '<div style="padding:14px 20px 0;display:flex;gap:8px">'
    for i, c in enumerate(['All', 'Strength', 'HIIT', 'Mobility']):
        st = 'background:#fff;color:#0A0A0A;font-weight:600' if i == 0 else 'border:1px solid #3A3A3F;color:#fff'
        out += '<span style="height:34px;padding:0 16px;border-radius:17px;%s;font-size:13px;display:flex;align-items:center">%s</span>' % (st, c)
    out += '</div><div style="padding:14px 20px 0;display:flex;flex-direction:column;gap:12px">'
    for t, d, c in VIDS[:2]:
        out += ('<div style="border-radius:18px;background:%s;overflow:hidden"><div style="height:132px;background:#1E1E21;display:flex;align-items:center;justify-content:center;position:relative">%s'
                '<span style="position:absolute;right:10px;bottom:8px;background:#0A0A0A;font-size:12px;font-weight:600;padding:3px 8px;border-radius:8px">%s</span></div>'
                '<div style="padding:12px 16px;display:flex;justify-content:space-between;align-items:center"><div style="font-size:16px;font-weight:600">%s</div><div style="font-size:13px;color:#A8A8AD">%s</div></div></div>'
                % (card, playbtn(46), d, t, c))
    out += '</div><div style="padding:16px 20px 0;font-size:12px;color:#A8A8AD;font-weight:600;letter-spacing:.12em">FOLLOW BETTERME</div>'
    out += '<div style="padding:10px 20px 0;display:flex;gap:8px">'
    for k, l in SOC:
        out += ('<a href="#" style="flex:1;height:46px;border-radius:23px;border:1px solid #3A3A3F;color:#fff;text-decoration:none;display:flex;align-items:center;justify-content:center;gap:8px;font-size:13px;font-weight:500">%s%s</a>'
                % (svg(IC[k], 18), l))
    out += '</div><div style="flex:1"></div>'
    out += tabbar(['Home', 'Classes', 'Pass', 'Videos', 'Profile'], 3)
    return phone('#0A0A0A', out)

# ---------- D3 Poster ----------
def d3():
    H = "font-family:Anton,Inter,sans-serif"
    out = ('<div style="height:268px;background:#EE3428;color:#0A0A0A;padding:26px 22px 20px;box-sizing:border-box;display:flex;flex-direction:column">'
           '<div style="display:flex;justify-content:space-between;align-items:center"><img src="%s" alt="BetterMe logo" style="height:40px;width:auto;filter:brightness(0)">'
           '<div style="font-size:13px;font-weight:600;letter-spacing:.1em">YOUTUBE</div></div>'
           '<h2 style="margin:18px 0 0;%s;font-size:96px;line-height:.95;font-weight:400;text-transform:uppercase">Watch</h2>'
           '<div style="flex:1"></div><div style="display:flex;align-items:center;justify-content:space-between"><div style="font-size:16px;font-weight:600">Every workout, in one place</div>'
           '<a href="#" style="height:44px;padding:0 18px;border-radius:22px;background:#0A0A0A;color:#fff;font-size:14px;font-weight:600;display:flex;align-items:center;text-decoration:none">Open channel</a></div></div>' % (LOGO_NEW, H))
    out += '<div style="padding:18px 22px 0;font-size:12px;font-weight:600;letter-spacing:.14em;color:#A8A8AD">LATEST</div><div style="padding:10px 22px 0;display:flex;gap:10px">'
    for t, d, c in VIDS[:2]:
        out += ('<div style="flex:1"><div style="height:104px;border-radius:18px;background:#1A1A1C;border:1.5px solid #3A3A3F;box-sizing:border-box;display:flex;align-items:center;justify-content:center">%s</div>'
                '<div style="font-size:15px;font-weight:600;margin-top:8px">%s</div><div style="font-size:12px;color:#A8A8AD">%s</div></div>' % (playbtn(38), t, d))
    out += '</div><div style="padding:18px 22px 0;font-size:12px;font-weight:600;letter-spacing:.14em;color:#A8A8AD">FOLLOW</div><div style="padding:10px 22px 0;display:flex;flex-direction:column;gap:8px">'
    for k, l in SOC:
        out += ('<a href="#" style="height:52px;border-radius:16px;background:#141414;color:#fff;text-decoration:none;display:flex;align-items:center;justify-content:space-between;padding:0 16px;font-size:15px;font-weight:600">'
                '<span style="display:flex;align-items:center;gap:12px">%s%s</span><span style="color:#EE3428;font-size:18px" aria-hidden="true">&rarr;</span></a>' % (svg(IC[k], 22), l))
    out += '</div><div style="flex:1"></div>'
    out += tabbar(['Home', 'Classes', 'Shop', 'Videos', 'Me'], 3)
    return phone('#0A0A0A', out)

# ---------- D4 Pass ----------
def d4():
    H = "font-family:Sora,Inter,sans-serif"
    card, line = '#18181A', '#2A2A2E'
    out = ('<div style="padding:28px 20px 0;display:flex;align-items:center;justify-content:space-between"><h2 style="margin:0;%s;font-size:28px;font-weight:700">Videos &amp; social</h2>'
           '<img src="%s" alt="BetterMe logo" style="height:34px;width:auto"></div>' % (H, LOGO_NEW))
    out += '<div style="padding:16px 20px 0;display:flex;gap:10px">'
    for k, l in SOC:
        out += ('<a href="#" style="flex:1;height:96px;border-radius:22px;background:%s;border:1px solid %s;color:#fff;text-decoration:none;padding:14px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:space-between">'
                '<span style="color:#EE3428">%s</span><span style="font-size:13px;font-weight:600">%s</span></a>' % (card, line, svg(IC[k], 24), l))
    out += '</div>'
    out += '<div style="padding:20px 20px 8px;display:flex;justify-content:space-between;align-items:baseline"><div style="%s;font-size:18px;font-weight:700">Workout library</div><div style="font-size:13px;color:#EE3428;font-weight:600">Open YouTube</div></div>' % H
    out += '<div style="padding:0 20px;display:flex;flex-direction:column;gap:10px">'
    for t, d, c in VIDS:
        out += ('<div style="border-radius:20px;background:%s;border:1px solid %s;padding:10px;display:flex;align-items:center;gap:14px"><div style="width:96px;height:58px;border-radius:14px;background:#26262A;display:flex;align-items:center;justify-content:center;flex-shrink:0">%s</div>'
                '<div style="flex:1"><div style="font-size:15px;font-weight:600">%s</div><div style="font-size:12px;color:#A8A8AD;margin-top:2px">%s &middot; %s</div></div></div>' % (card, line, playbtn(28), t, c, d))
    out += '</div><div style="flex:1"></div>'
    out += tabbar(['Home', 'Classes', 'Pass', 'Videos', 'Profile'], 3)
    return phone('#0C0C0D', out)

# ---------- D5 Console ----------
def d5():
    M = "font-family:'JetBrains Mono',monospace"
    out = ('<div style="padding:28px 20px 0;display:flex;align-items:center;justify-content:space-between"><div><div style="%s;font-size:12px;color:#A8A8AD">YOUTUBE &middot; BETTERME</div>'
           '<h2 style="margin:2px 0 0;font-size:28px;font-weight:600;letter-spacing:-.01em">Workout videos</h2></div><img src="%s" alt="BetterMe logo" style="height:34px;width:auto"></div>' % (M, LOGO_NEW))
    out += ('<div style="margin:14px 20px 0;height:38px;border-radius:12px;background:#161618;padding:3px;box-sizing:border-box;display:flex;gap:3px">'
            '<div style="flex:1;border-radius:9px;background:#2A2A2E;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:600">All</div>'
            '<div style="flex:1;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:13px;color:#A8A8AD">Strength</div>'
            '<div style="flex:1;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:13px;color:#A8A8AD">HIIT</div>'
            '<div style="flex:1;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:13px;color:#A8A8AD">Mobility</div></div>')
    out += '<div style="padding:12px 20px 0;display:flex;flex-direction:column">'
    for i, (t, d, c) in enumerate(VIDS):
        out += ('<div style="height:76px;border-bottom:1px solid #202023;display:flex;align-items:center;gap:12px"><div style="%s;font-size:12px;color:#A8A8AD;width:18px">%d</div>'
                '<div style="width:96px;height:54px;border-radius:10px;background:#1C1C1F;display:flex;align-items:center;justify-content:center;flex-shrink:0">%s</div>'
                '<div style="flex:1"><div style="font-size:14px;font-weight:600">%s</div><div style="font-size:12px;color:#A8A8AD">%s</div></div>'
                '<div style="%s;font-size:12px;color:#EE3428;font-weight:700">%s</div></div>' % (M, i + 1, playbtn(24), t, c, M, d.replace(' min', ':00').replace('min', '')))
    out += '</div><div style="padding:16px 20px 0;display:flex;gap:8px">'
    for k, l in SOC:
        out += ('<a href="#" style="flex:1;height:44px;border-radius:12px;border:1px solid #3F3F45;color:#fff;text-decoration:none;display:flex;align-items:center;justify-content:center;gap:8px;font-size:13px;font-weight:500">%s%s</a>' % (svg(IC[k], 18), l))
    out += '</div><div style="flex:1"></div>'
    out += tabbar(['Home', 'Classes', 'Pass', 'Videos', 'Profile'], 3)
    return phone('#0D0D0E', out)

FILES = {'Main.dc.html': d1, 'Schedule.dc.html': d2, 'Poster.dc.html': d3, 'Pass.dc.html': d4, 'Console.dc.html': d5}
VIDTAB = {'Main.dc.html': 'Videos', 'Schedule.dc.html': 'Videos', 'Poster.dc.html': 'Videos', 'Pass.dc.html': 'Videos', 'Console.dc.html': 'Videos'}

for fn, fnc in FILES.items():
    s = open(W + fn).read()
    if LOGO_OLD in s:
        s = s.replace(LOGO_OLD, LOGO_NEW)
    if 'VIDEOS -->' not in s:
        s = s.replace('width:880px;height:900px', 'width:1340px;height:900px', 1)
        s = s.replace('"width":880,"height":900', '"width":1340,"height":900', 1)
        # insert Videos tab before client's Profile/Me tab
        marker = '<circle cx="12" cy="8" r="4"/>'
        if marker in s:
            i = s.index(marker)
            j = s.rfind('<div style="display:flex;flex-direction:column;align-items:center;gap:4px', 0, i)
            s = s[:j] + tab('play', 'Videos', False) + s[j:]
        tail = '\n\n</div>\n</div>\n</x-dc>'
        assert tail in s, fn
        s = s.replace(tail, '\n\n' + fnc() + '\n</div>\n</div>\n</x-dc>', 1)
    open(W + fn, 'w').write(s)
    print(fn, len(s))
