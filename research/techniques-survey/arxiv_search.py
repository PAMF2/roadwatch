# Run arXiv API searches (title/abstract fields), print id, date, title. Usage: python arxiv_search.py out.txt "query1" "query2" ...
import sys, re, time, urllib.request, urllib.parse
out = open(sys.argv[1], 'a', encoding='utf-8', newline='\n')
for q in sys.argv[2:]:
    url = 'https://export.arxiv.org/api/query?search_query=' + urllib.parse.quote(q, safe=':+()') + '&max_results=15&sortBy=relevance'
    try:
        x = urllib.request.urlopen(url, timeout=40).read().decode('utf-8')
    except Exception as e:
        x = ''; print('ERR', e)
    tot = re.search(r'totalResults>(\d+)', x)
    line = f'== {q} | total {tot.group(1) if tot else "?"}'
    print(line); out.write(line + '\n')
    for e in re.findall(r'<entry>(.*?)</entry>', x, re.S):
        i = re.search(r'<id>(.*?)</id>', e).group(1).split('/abs/')[-1]
        t = re.sub(r'\s+', ' ', re.search(r'<title>(.*?)</title>', e, re.S).group(1))
        p = re.search(r'<published>(.*?)</published>', e).group(1)[:10]
        if p >= '2021-06':
            line = f'{i} {p} {t[:140]}'
            print(line); out.write(line + '\n')
    time.sleep(3.2)
