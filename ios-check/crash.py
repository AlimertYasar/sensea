import glob, json, os
for f in sorted(glob.glob(os.path.expanduser('~/Library/Logs/DiagnosticReports/Sensea*.ips'))):
    print('@@CRASH', f)
    d = json.loads(open(f).read().split('\n', 1)[1])
    print(d.get('exception'), d.get('termination'), d.get('asi'), d.get('lastExceptionBacktrace') and 'has exception backtrace')
    images = d['usedImages']
    def frames(fs):
        for x in fs[:45]:
            print('   ', images[x['imageIndex']].get('name'), x.get('symbol', hex(x['imageOffset']))[:200], x.get('sourceFile', ''), x.get('sourceLine', ''))
    if d.get('lastExceptionBacktrace'): frames(d['lastExceptionBacktrace'])
    for i, t in enumerate(d['threads']):
        if t.get('triggered'): print('thread', i, t.get('name') or t.get('queue')); frames(t['frames'])
        else: print('other', i, t.get('name') or t.get('queue'), [x.get('symbol', '?')[:50] for x in t['frames'][:4]])
