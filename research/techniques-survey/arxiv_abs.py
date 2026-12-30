# Fetch arXiv abstracts by id list. Usage: python arxiv_abs.py out.txt id1,id2,...
import sys, re, urllib.request
x = urllib.request.urlopen('https://export.arxiv.org/api/query?max_results=60&id_list=' + sys.argv[2], timeout=60).read().decode('utf-8')
out = open(sys.argv[1], 'a', encoding='utf-8', newline='\n')
for e in re.findall(r'<entry>(.*?)</entry>', x, re.S):
    i = re.search(r'<id>(.*?)</id>', e).group(1).split('/abs/')[-1]
    t = re.sub(r'\s+', ' ', re.search(r'<title>(.*?)</title>', e, re.S).group(1))
    s = re.sub(r'\s+', ' ', re.search(r'<summary>(.*?)</summary>', e, re.S).group(1))
    p = re.search(r'<published>(.*?)</published>', e).group(1)[:10]
    c = re.search(r'<arxiv:comment[^>]*>(.*?)</arxiv:comment>', e, re.S)
    out.write(f'### {i} | {p} | {t}\n{s}\nCOMMENT: {c.group(1).strip() if c else ""}\n\n')
    print('###', i, '|', p, '|', t)
