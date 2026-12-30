# Fetch arXiv HTML full text of papers and save as plain text. Usage: python arxiv_html.py id1 id2 ...
import sys, re, html, time, urllib.request
for i in sys.argv[1:]:
    try:
        r = urllib.request.urlopen(urllib.request.Request('https://arxiv.org/html/' + i, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60)
        h = r.read().decode('utf-8', 'replace')
        t = re.sub(r'<(script|style|svg)[^>]*>.*?</\1>', ' ', h, flags=re.S)
        t = re.sub(r'<annotation[^>]*>.*?</annotation>', ' ', t, flags=re.S)
        t = re.sub(r'</(p|div|h\d|li|tr|section)>', '\n', t)
        t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
        t = re.sub(r'[ \t]+', ' ', t); t = re.sub(r'\n\s*\n+', '\n', t)
        open(f'raw/html_{i}.txt', 'w', encoding='utf-8', newline='\n').write(t)
        print(i, r.status, len(h), 'bytes html,', len(t), 'chars text')
    except Exception as e:
        print(i, 'ERR', e)
    time.sleep(2)
