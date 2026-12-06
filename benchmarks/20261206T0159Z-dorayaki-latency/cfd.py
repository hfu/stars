import re
def load(f):
    d = {}
    for l in open(f):
        if l.startswith('#') or not l.strip(): continue
        k, v = l.rsplit(' ', 1); d[k] = float(v)
    return d
a, b = load('cfd_before.txt'), load('cfd_after.txt')
want = ('cloudflared_tunnel_total_requests', 'cloudflared_tunnel_request_errors', 'cloudflared_tunnel_concurrent', 'cloudflared_tunnel_ha', 'cloudflared_proxy_connect_latency_sum', 'cloudflared_proxy_connect_latency_count',
        'quic_client_lost_packets', 'quic_client_latest_rtt', 'quic_client_smoothed_rtt', 'quic_client_min_rtt', 'quic_client_sent_bytes', 'quic_client_dropped', 'quic_client_congestion_window', 'quic_client_total_connections', 'quic_client_closed', 'cloudflared_tunnel_response_by_code', 'quic_client_mtu')
for w in want:
    ks = [k for k in b if k.startswith(w)]
    if w in ('quic_client_lost_packets', 'quic_client_sent_bytes'):
        print(w, 'delta total: %.0f (before total %.0f)' % (sum(b[k] - a.get(k, 0) for k in ks), sum(a.get(k, 0) for k in ks)))
        for k in ks:
            if b[k] - a.get(k, 0) > 0: print('    +%.0f %s' % (b[k] - a.get(k, 0), k[len(w):][:90]))
    else:
        for k in ks[:8]: print(k[:95], a.get(k), '->', b[k])
