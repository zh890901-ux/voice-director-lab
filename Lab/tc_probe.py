"""TC2 能力探针小工具（只读默认；--set 才写）。
用法: python tc_probe.py states <regex>            # 读当前 states 匹配项
      python tc_probe.py get <name> [name...]
      python tc_probe.py set name=value [name=value...]
"""
import http.client, re, sys, time, urllib.parse

HOST, PORT = '192.168.100.2', 5952


def _get(path, timeout=4.0):
    c = http.client.HTTPConnection(HOST, PORT, timeout=timeout)
    try:
        c.request('GET', path, headers={'Connection': 'close'})
        r = c.getresponse()
        return r.status, r.read().decode('utf-8', 'replace')
    finally:
        c.close()


def states():
    st, body = _get('/v1/dictionary?key=shortcut_states')
    if st != 200:
        raise SystemExit('states HTTP %s' % st)
    return dict(re.findall(r'<shortcut_state name="([^"]+)" value="([^"]*)"', body))


def short(name, value=None):
    q = {'name': name}
    if value is not None:
        q['value'] = value
    st, body = _get('/v1/shortcut?' + urllib.parse.urlencode(q))
    return st, body.strip().replace('\n', ' ')[:120]


def main(argv):
    if not argv:
        print(__doc__)
        return
    cmd = argv[0]
    if cmd == 'states':
        pat = re.compile(argv[1] if len(argv) > 1 else '.')
        cur = states()
        for k in sorted(cur):
            if pat.search(k):
                print(k, '=', cur[k])
    elif cmd == 'get':
        cur = states()
        for k in argv[1:]:
            print(k, '=', cur.get(k, '<missing>'))
    elif cmd == 'set':
        for pair in argv[1:]:
            k, _, v = pair.partition('=')
            st, body = short(k, v)
            time.sleep(0.35)
            cur = states()
            print('SET', k, '=', v, '-> HTTP', st, repr(body), '| now', cur.get(k, '<missing>'))


if __name__ == '__main__':
    main(sys.argv[1:])
