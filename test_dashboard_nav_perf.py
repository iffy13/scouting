import pathlib, re
s = pathlib.Path("site/dashboard.html").read_text()
for needle in ['data-tab="sending"','id="send-badge"','id="needs"','id="gq"','data-panel="sending"',
 'flushLazy(curTab())','drawInbox.limit','debounce(drawLeadSearch, 150)','content-visibility:auto',
 'v1.2.0','"today" || t === "home"','data-lq="Muse quality batch"','No batches yet']:
    assert needle in s, needle
tabs = re.findall(r'data-tab="(\w+)"', s)
assert tabs[:5] == ["overview","inbox","market","leads","sending"], tabs
assert 'data-tab="market" aria-selected="false" class="tab-tucked"' in s
assert 'data-tab="controls" aria-selected="false" class="tab-tucked"' in s
# heavy hidden-panel renders are lazy, not eager in render()
assert 'lazy("leads"' in s and 'lazy("controls"' in s and 'lazy("market"' in s
print("nav/perf wiring ok; tabs:", tabs)
