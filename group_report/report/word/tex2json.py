"""Turn the report's main.tex into a list of blocks for build_docx.js.
Expands report_numbers.tex macros, converts figures to PNG, numbers figures."""
import json, os, re, sys
import fitz

REP = sys.argv[1]            # report folder (main.tex, report_numbers.tex, figures/)
OUT = sys.argv[2]            # build folder
os.makedirs(OUT, exist_ok=True)
src = open(os.path.join(REP, 'main.tex')).read()
nums = open(os.path.join(REP, 'report_numbers.tex')).read()

macros = {}
for m in re.finditer(r'\\newcommand\{\\(\w+)\}\{([^}]*)\}', nums):
    macros[m.group(1)] = m.group(2)
macros['pct'] = '\\,\\%'

body = src[src.index('\\begin{multicols*}{2}') + len('\\begin{multicols*}{2}'):src.rindex('\\end{multicols*}')]
body = body.replace('\\end{multicols*}\n\\clearpage\n\\begin{multicols*}{2}', '\\PAGEBREAKX')
body = re.sub(r'\\csname @@input\\endcsname (\S+)', lambda m: open(os.path.join(REP, m.group(1))).read(), body)
body = re.sub(r'(?m)^%.*$', '', body)
body = body.replace('\\raggedcolumns', '').replace('\\vspace{3pt}', '')

# figure numbering
labels = {}
for i, m in enumerate(re.finditer(r'\\PaperFigure\[[^\]]*\]\{[^}]*\}\{\}\{\}\s*\{.*?\}\s*\{(fig:[\w-]+)\}', body, re.S)):
    labels[m.group(1)] = str(i + 1)
labels['tab:variables'] = '1'
labels['tab:summary'] = '2'

MATH = [(r'\Delta', 'Δ'), (r'\sigma', 'σ'), (r'\tau', 'τ'), (r'\pm', '±'), (r'\in', '∈'),
        (r'\mathrm', ''), (r'\,', '\u2009')]


def expand(s):
    for _ in range(3):
        s = re.sub(r'\\([A-Za-z]+)(\\ |\{\})?', lambda m: macros[m.group(1)] + (' ' if m.group(2) == '\\ ' else '')
                   if m.group(1) in macros else m.group(0), s)
    return s


def math_runs(m):
    t = m
    if '\\overline' in t:  # S = 1 - mean|...|
        t = t.replace('\\overline{|d_\\mathrm{twin}-d_\\mathrm{robot}|}', 'mean|d_twin − d_robot|')
    for a, b in MATH:
        t = t.replace(a, b)
    t = t.replace('^{-1}', '⁻¹').replace('{', '').replace('}', '').replace('-', '−').replace('=', ' = ')
    t = t.replace(' = ', '=') if len(t) < 6 else t
    return [{'t': t, 'i': True}]


def inline(s):
    """LaTeX paragraph text -> list of runs {t, b, i, m}."""
    s = expand(s)
    s = re.sub(r'(Fig\.|Figure|Table)~\\ref\{([^}]*)\}', lambda m: m.group(1) + '\u00a0' + labels[m.group(2)], s)
    s = s.replace('\\allowbreak', '').replace('\\par', '')
    s = re.sub(r'\s+', ' ', s).strip()
    runs = []
    pos = 0
    pat = re.compile(r'\\(textbf|emph|texttt)\{((?:[^{}]|\{[^{}]*\})*)\}|\$([^$]*)\$')
    for m in pat.finditer(s):
        if m.start() > pos:
            runs.append({'t': s[pos:m.start()]})
        if m.group(3) is not None:
            runs += math_runs(m.group(3))
        else:
            kind = {'textbf': 'b', 'emph': 'i', 'texttt': 'm'}[m.group(1)]
            for r in inline_plain(m.group(2)):
                r[kind] = True
                runs.append(r)
        pos = m.end()
    if pos < len(s):
        runs.append({'t': s[pos:]})
    for r in runs:
        r['t'] = clean(r['t'])
    return [r for r in runs if r['t']]


def inline_plain(s):
    inner = re.compile(r'\$([^$]*)\$')
    out, pos = [], 0
    for m in inner.finditer(s):
        if m.start() > pos:
            out.append({'t': s[pos:m.start()]})
        out += math_runs(m.group(1))
        pos = m.end()
    if pos < len(s):
        out.append({'t': s[pos:]})
    return out


def clean(t):
    t = t.replace('``', '“').replace("''", '”').replace('---', '—').replace('--', '–')
    t = t.replace('\\,', '\u2009').replace('~', '\u00a0').replace('\\%', '%')
    t = t.replace('\\_', '_').replace('\\{', '{').replace('\\}', '}').replace('\\ ', ' ')
    t = t.replace('<', '<').replace('{}', '')
    t = re.sub(r'(?<=\w)\.\\ ', '. ', t)
    return t


blocks = []
# split into chunks on structural commands
tok = re.compile(r'\\PAGEBREAKX|\\section\*?\{([^}]*)\}|\\subsection\*\{([^}]*)\}|'
                 r'\\PaperFigure\[(\d+)mm\]\{([^}]*)\}\{\}\{\}\s*\{(.*?)\}\s*\{(fig:[\w-]+)\}|'
                 r'\\begin\{minipage\}.*?\\end\{minipage\}|'
                 r'\{\\small\\raggedright(.*?)\\par\}|\{\\footnotesize(.*?)\\par\}', re.S)
pos = 0
secno = 0


def paras(text):
    for p in re.split(r'\n\s*\n', text):
        if p.strip():
            blocks.append({'type': 'p', 'runs': inline(p)})


for m in tok.finditer(body):
    paras(body[pos:m.start()])
    g = m.group(0)
    if g == '\\PAGEBREAKX':
        blocks.append({'type': 'pagebreak'})
    elif g.startswith('\\section'):
        star = g.startswith('\\section*')
        if not star:
            secno += 1
        blocks.append({'type': 'h1', 'text': (f'{secno}. ' if not star else '') + clean(m.group(1))})
    elif g.startswith('\\subsection'):
        blocks.append({'type': 'h2', 'text': clean(m.group(2))})
    elif g.startswith('\\PaperFigure'):
        pdf = os.path.join(REP, m.group(4))
        png = os.path.join(OUT, os.path.basename(pdf).replace('.pdf', '.png'))
        page = fitz.open(pdf)[0]
        page.get_pixmap(dpi=300).save(png)
        blocks.append({'type': 'fig', 'png': png, 'hmm': int(m.group(3)),
                       'wpt': page.rect.width, 'hpt': page.rect.height,
                       'num': labels[m.group(6)], 'cap': inline(m.group(5))})
    elif g.startswith('\\begin{minipage}'):
        cap = re.search(r'\\captionof\{table\}\{(.*?)\}\s*\\label', g, re.S).group(1)
        rows = []
        tab = g[g.index('\\midrule'):g.index('\\bottomrule')].replace('\\midrule', '')
        head = g[g.index('\\toprule') + 8:g.index('\\midrule')]
        for line in [head] + tab.split('\\\\'):
            if line.strip():
                rows.append([inline(c) for c in line.replace('\\\\', '').split('&')])
        blocks.append({'type': 'table', 'cap': inline(cap), 'rows': rows})
    elif g.startswith('{\\small'):
        for part in m.group(7).split('\\par'):
            if part.strip():
                blocks.append({'type': 'p', 'small': True, 'runs': inline(part)})
    elif g.startswith('{\\footnotesize'):
        for ref in re.split(r'\\\\', m.group(8)):
            blocks.append({'type': 'ref', 'runs': inline(ref)})
    pos = m.end()
paras(body[pos:])

title = re.search(r'\\newcommand\{\\PaperTitle\}\{(.*)\}', src).group(1)
json.dump({'title': clean(title), 'blocks': blocks}, open(os.path.join(OUT, 'report.json'), 'w'), ensure_ascii=False, indent=1)
print(len(blocks), 'blocks;', sum(b['type'] == 'fig' for b in blocks), 'figures')
