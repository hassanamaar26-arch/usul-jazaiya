"""Convert the 40 lesson markdown files into app data (www/data/lessons.js)."""
import re, glob, os, json, html as H
import markdown

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'src', 'lessons')
OUT = os.path.join(ROOT, 'www', 'data')

BOX = {'🧩': 'ex', '⚠️': 'trap', '⚠': 'trap', '🧠': 'mnem', '💡': 'anal', '🔗': 'link', '📌': 'note'}
LIST_RE = re.compile(r'^\s*(?:[-*+]|\d+\.)\s')


def fixlists(md):
    out, prev = [], ''
    for ln in md.split('\n'):
        is_list = bool(LIST_RE.match(ln))
        is_tab = ln.lstrip().startswith('|')
        prev_list = bool(LIST_RE.match(prev)) or prev.startswith('    ')
        prev_tab = prev.lstrip().startswith('|')
        if prev.strip() and ((is_list and not prev_list) or (is_tab and not prev_tab)):
            out.append('')
        out.append(ln)
        prev = ln
    return '\n'.join(out)


def boxify(md):
    out = []
    for b in re.split(r'\n\s*\n', md):
        s = b.lstrip()
        cls = next((c for e, c in BOX.items() if s.startswith(e)), None)
        if cls:
            # drop the leading emoji: the box draws its own icon
            for e in BOX:
                if s.startswith(e):
                    s = s[len(e):].lstrip('️').lstrip()
                    break
            out.append(f'<div class="box {cls}" markdown="1">\n\n{s}\n\n</div>')
        else:
            out.append(b)
    return '\n\n'.join(out)


def strip_tags(s):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def main():
    os.makedirs(OUT, exist_ok=True)
    lessons, cards = [], []
    bab, fasl = '', ''
    for f in sorted(glob.glob(os.path.join(SRC, 'l[0-9][0-9].md'))):
        n = int(os.path.basename(f)[1:3])
        txt = open(f, encoding='utf-8').read()
        assert 'ملزمة' not in txt and 'المحاضرات' not in txt, f
        title = meta = ''
        body, starts = [], []
        for ln in txt.split('\n'):
            if ln.startswith('@@BAB2 '):
                fasl = ln[7:].strip(); starts.append(('fasl', fasl))
            elif ln.startswith('@@BAB '):
                bab = ln[6:].strip(); fasl = ''; starts.append(('bab', bab))
            elif ln.startswith('# ') and not title:
                title = ln[2:].strip()
            elif ln.startswith('### ') and not meta and not body:
                meta = ln[4:].strip()
            elif title:
                body.append(ln)
        num, _, name = title.partition(':')
        md = boxify(fixlists('\n'.join(body)))
        h = markdown.markdown(md, extensions=['tables', 'md_in_html', 'sane_lists'])
        # stars → badges
        h = h.replace('⭐⭐', '<i class="hy hy2" aria-label="مهم جداً"></i>').replace('⭐', '<i class="hy" aria-label="مهم"></i>')
        # wrap tables for horizontal scroll
        h = h.replace('<table>', '<div class="tw"><table>').replace('</table>', '</table></div>')
        # h2 ids for in-lesson outline
        secs = []
        def h2(m):
            i = len(secs)
            secs.append(strip_tags(m.group(1)))
            return f'<h2 id="s{i}">{m.group(1)}</h2>'
        h = re.sub(r'<h2>(.*?)</h2>', h2, h)
        # flashcards: traps + mnemonics
        for m in re.finditer(r'<div class="box (trap|mnem)">(.*?)</div>', h, re.S):
            t = strip_tags(m.group(2))
            t = re.sub(r'^(فخ امتحاني|تنبيه مهم|تنبيه|للحفظ[^:]*)\s*:\s*', '', t)
            heads = list(re.finditer(r'<h[234][^>]*>(.*?)</h[234]>', h[:m.start()]))
            topic = strip_tags(heads[-1].group(1)) if heads else name.strip()
            topic = re.sub(r'\s*[⭐]+\s*', '', topic).strip()
            topic = re.sub(r'^\d+\.\s*', '', topic)
            t = re.sub(r'«\s+', '«', re.sub(r'\s+»', '»', t))
            cards.append({'l': n, 'k': m.group(1), 't': t, 'h': topic})
        words = len(strip_tags(h).split())
        p = re.search(r'ص\s*([\d]+)\s*–\s*([\d]+)', meta)
        lessons.append({
            'n': n, 'num': num.strip(), 'name': name.strip(), 'meta': meta,
            'bab': bab, 'fasl': fasl, 'starts': starts,
            'pages': [int(p.group(1)), int(p.group(2))] if p else None,
            'mins': max(3, round(words / 170)), 'secs': secs, 'html': h,
        })
    js = 'window.LESSONS=' + json.dumps(lessons, ensure_ascii=False) + ';\nwindow.CARDS=' + json.dumps(cards, ensure_ascii=False) + ';\n'
    open(os.path.join(OUT, 'lessons.js'), 'w', encoding='utf-8').write(js)
    print(len(lessons), 'lessons,', len(cards), 'cards,', round(len(js) / 1024), 'KB')
    quiz = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'src', 'quiz', 'q[0-9][0-9].json'))):
        n = int(os.path.basename(f)[1:3])
        for i, q in enumerate(json.load(open(f, encoding='utf-8'))):
            assert len(q['o']) == 5 and len(set(q['o'])) == 5, (f, i)
            quiz.append({'id': f'{n:02d}-{i:02d}', 'l': n, 'q': q['q'], 'o': q['o'], 'e': q['e']})
    open(os.path.join(OUT, 'quiz.js'), 'w', encoding='utf-8').write('window.QUIZ=' + json.dumps(quiz, ensure_ascii=False) + ';\n')
    print(len(quiz), 'questions')


if __name__ == '__main__':
    main()
