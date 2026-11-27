"""Движок генерации отчётов: выполнение SQL в PostgreSQL, рендер «скриншотов»
в стиле DBeaver (dark) и сборка docx по шаблону титульного листа МИРЭА."""
import datetime as dt
import decimal
import html
import json
import os
import re
import shutil
import subprocess
import copy

import psycopg2
import psycopg2.extensions
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PostgresLexer, BashLexer

import config as C

# --------------------------------------------------------------------------
# Разбиение SQL-скрипта на отдельные операторы (как Alt+X в DBeaver)
# --------------------------------------------------------------------------

def split_sql(sql):
    out, buf, i, n = [], [], 0, len(sql)
    while i < n:
        ch = sql[i]
        if sql.startswith('--', i):
            j = sql.find('\n', i)
            j = n if j < 0 else j
            buf.append(sql[i:j]); i = j; continue
        if sql.startswith('/*', i):
            j = sql.find('*/', i) + 2
            buf.append(sql[i:j]); i = j; continue
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'" and j + 1 < n and sql[j + 1] == "'":
                    j += 2; continue
                if sql[j] == "'":
                    break
                j += 1
            buf.append(sql[i:j + 1]); i = j + 1; continue
        if ch == '$':
            m = re.match(r'\$[A-Za-z_]*\$', sql[i:])
            if m:
                tag = m.group(0)
                j = sql.find(tag, i + len(tag))
                j = n if j < 0 else j + len(tag)
                buf.append(sql[i:j]); i = j; continue
        if ch == ';':
            stmt = ''.join(buf).strip()
            if _has_code(stmt):
                out.append(stmt)
            buf = []; i += 1; continue
        buf.append(ch); i += 1
    stmt = ''.join(buf).strip()
    if _has_code(stmt):
        out.append(stmt)
    return out


def _has_code(s):
    s = re.sub(r'--[^\n]*', '', s)
    s = re.sub(r'/\*.*?\*/', '', s, flags=re.S)
    return bool(s.strip())

# --------------------------------------------------------------------------
# Выполнение
# --------------------------------------------------------------------------

class Result:
    def __init__(self):
        self.items = []   # dict(kind=rows|cmd|error, ...)
        self.notices = []
        self.elapsed_ms = 0

    @property
    def grids(self):
        return [x for x in self.items if x['kind'] == 'rows']

    @property
    def errors(self):
        return [x for x in self.items if x['kind'] == 'error']

    def last_grid(self):
        g = self.grids
        return g[-1] if g else None


class Runner:
    def __init__(self, specs):
        self.specs = specs          # name -> dict(dbname, user, password, host)
        self.conns = {}

    def conn(self, name):
        c = self.conns.get(name)
        if c is None or c.closed:
            c = psycopg2.connect(**self.specs[name])
            c.autocommit = True
            with c.cursor() as cur:
                cur.execute("SET TIME ZONE 'Europe/Moscow'")
            self.conns[name] = c
        return c

    def close(self, name):
        c = self.conns.pop(name, None)
        if c:
            c.close()

    def close_all(self):
        for k in list(self.conns):
            self.close(k)

    def run(self, sql, conn='main', cont=False):
        res = Result()
        try:
            c = self.conn(conn)
        except psycopg2.OperationalError as e:
            lines = [l.strip() for l in str(e).strip().splitlines()]
            fat = [l for l in lines if 'FATAL' in l or 'DETAIL' in l]
            msg = '\n'.join(re.sub(r'^.*?FATAL:\s*', 'FATAL: ', l) for l in (fat or lines[-1:]))
            res.items.append(dict(kind='error', code='08004', msg=msg, sql=sql))
            return res
        t0 = dt.datetime.now()
        for st in split_sql(sql):
            cur = c.cursor()
            del c.notices[:]
            s0 = dt.datetime.now()
            try:
                cur.execute(st)
                ms = (dt.datetime.now() - s0).total_seconds() * 1000
                if cur.description:
                    rows = cur.fetchall()
                    res.items.append(dict(kind='rows', cols=[d.name for d in cur.description],
                                          rows=rows, sql=st, ms=ms))
                else:
                    res.items.append(dict(kind='cmd', status=cur.statusmessage,
                                          rowcount=cur.rowcount, sql=st, ms=ms))
            except psycopg2.Error as e:
                res.items.append(dict(kind='error', code=e.pgcode, msg=(e.pgerror or str(e)).strip(), sql=st))
                res.notices += [x.strip() for x in c.notices]
                if not cont:
                    if c.get_transaction_status() != psycopg2.extensions.TRANSACTION_STATUS_IDLE:
                        with c.cursor() as rc:
                            rc.execute('ROLLBACK')
                    break
            res.notices += [x.strip() for x in c.notices]
            cur.close()
        res.elapsed_ms = (dt.datetime.now() - t0).total_seconds() * 1000
        if c.get_transaction_status() == psycopg2.extensions.TRANSACTION_STATUS_INERROR:
            with c.cursor() as rc:
                rc.execute('ROLLBACK')
        return res

# --------------------------------------------------------------------------
# Форматирование значений как в DBeaver
# --------------------------------------------------------------------------

def fmt(v):
    if v is None:
        return '[NULL]'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, dt.datetime):
        if v.tzinfo:
            off = v.utcoffset()
            sign = '+' if off >= dt.timedelta(0) else '-'
            hh = int(abs(off.total_seconds()) // 3600); mm = int(abs(off.total_seconds()) % 3600 // 60)
            return v.strftime('%Y-%m-%d %H:%M:%S.') + f'{v.microsecond // 1000:03d} {sign}{hh:02d}{mm:02d}'
        return v.strftime('%Y-%m-%d %H:%M:%S.') + f'{v.microsecond // 1000:03d}'
    if isinstance(v, dt.date):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        d = v.days; s = v.seconds
        return f'{d} days {s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}'
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, decimal.Decimal):
        return str(v)
    return str(v)

# --------------------------------------------------------------------------
# HTML-рендер «скриншотов»
# --------------------------------------------------------------------------

CSS = r"""
*{box-sizing:border-box}
body{margin:0;background:#1e1e1e;font-family:'Segoe UI','Liberation Sans','DejaVu Sans',sans-serif}
#shot{display:inline-block;background:#2b2b2b;color:#d4d4d4;min-width:900px;max-width:1700px;border:1px solid #3c3c3c}
.tabs{display:flex;background:#3c3f41;height:30px;align-items:flex-end;font-size:13px;color:#bbb;border-bottom:1px solid #555}
.tab{padding:6px 14px;border-right:1px solid #2b2b2b;white-space:nowrap}
.tab.act{background:#2b2b2b;color:#fff;border-top:2px solid #4a88c7}
.ico{display:inline-block;width:12px;height:12px;background:#5b9bd5;border-radius:2px;margin-right:6px;vertical-align:-1px}
.editor{display:flex;font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-size:15px;line-height:22px;padding:6px 0}
.side{width:34px;background:#313335;border-right:1px solid #3c3c3c}
.gut{color:#606366;text-align:right;padding:0 10px 0 8px;user-select:none;white-space:pre}
.code{margin:0;padding:0 18px 0 12px;white-space:pre;color:#d4d4d4}
.code .k,.code .kd,.code .kn,.code .kp,.code .kr,.code .ow{color:#7cb7ff;font-weight:bold}
.code .kt,.code .nb,.code .nf{color:#e5c07b;font-weight:bold}
.code .s,.code .s1,.code .s2,.code .sa,.code .se,.code .dl,.code .sd{color:#e8d58c}
.code .c,.code .c1,.code .cm,.code .cs{color:#7f9f7f;font-style:italic}
.code .m,.code .mi,.code .mf{color:#d4d4d4}
.code .o{color:#d4d4d4}.code .p{color:#d4d4d4}
.code .l, .code .ss{color:#e8d58c}
.splitter{height:6px;background:#3c3f41;border-top:1px solid #555;border-bottom:1px solid #555}
.rtabs{display:flex;background:#3c3f41;font-size:13px;color:#bbb}
.rtabs .tab.act{border-top:2px solid #e8a33d}
.grid{border-collapse:collapse;font-family:'Segoe UI','Liberation Sans',sans-serif;font-size:14px;margin:0}
.grid th{background:#3c3f41;color:#ddd;font-weight:normal;text-align:left;padding:4px 10px;border:1px solid #4b4b4b;white-space:nowrap}
.grid th .ct{display:inline-block;color:#8fb7e0;font-size:11px;margin-right:4px}
.grid td{padding:3px 10px;border:1px solid #444;white-space:pre;color:#d6d6d6}
.grid td.rn{background:#333537;color:#8a8a8a;text-align:right}
.grid td.null{color:#8a8a8a}
.grid td.num{text-align:right}
.grid tr.sel td{background:#2f4462}
.gwrap{padding:0;overflow:hidden}
.status{display:flex;justify-content:space-between;background:#313335;border-top:1px solid #4b4b4b;color:#aaa;font-size:12.5px;padding:4px 10px}
.out{font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-size:15px;line-height:23px;padding:6px 12px;white-space:pre;color:#d4d4d4;min-height:60px}
.search{margin:6px 10px 0;border:1px solid #555;background:#3a3a3a;color:#888;font-size:14px;padding:3px 8px}
.err{font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-size:14.5px;line-height:22px;padding:8px 12px;white-space:pre-wrap;color:#ff7b72;max-width:1500px}
.stats td{padding:4px 14px;border:1px solid #444;font-size:14px}
.stats th{background:#3c3f41;padding:4px 14px;border:1px solid #4b4b4b;font-weight:normal;color:#ddd;text-align:left}
.term{background:#0c0c0c;color:#cccccc;font-family:'JetBrains Mono','DejaVu Sans Mono',monospace;font-size:14.5px;line-height:21px;padding:10px 14px;white-space:pre-wrap;word-break:break-all;max-width:1300px}
.term .pr{color:#16c60c}
.ttl{background:#1f1f1f;color:#ccc;font-size:13px;padding:6px 12px;border-bottom:1px solid #333}
.legend{font-size:13px;color:#aaa;padding:6px 12px;background:#333}
"""

_fmt = HtmlFormatter(nowrap=True)


def _code_html(code, lang='sql'):
    lexer = BashLexer() if lang == 'bash' else PostgresLexer()
    h = highlight(code.rstrip('\n'), lexer, _fmt)
    n = code.rstrip('\n').count('\n') + 1
    gut = '\n'.join(str(i) for i in range(1, n + 1))
    return f'<div class="editor"><div class="side"></div><div class="gut">{gut}</div><pre class="code">{h}</pre></div>'


def _tabs(title, label=None):
    label = html.escape(label or C.DB_LABEL)
    t = ''.join(f'<div class="tab"><span class="ico"></span>&lt;{C.DB_LABEL}&gt; {n}</div>' for n in ('Tables.sql', 'Console'))
    return f'<div class="tabs">{t}<div class="tab act"><span class="ico"></span>*&lt;{label}&gt; {html.escape(title)}</div></div>'


def _is_num(v):
    return isinstance(v, (int, float, decimal.Decimal)) and not isinstance(v, bool)


def _grid_html(g, max_rows=40, title='Results 1'):
    cols, rows = g['cols'], g['rows']
    def numcol(i):
        for r in rows:
            if r[i] is not None:
                return _is_num(r[i])
        return False
    head = '<tr><th></th>' + ''.join(f'<th><span class="ct">123</span>{html.escape(c)}</th>' if numcol(i) else f'<th><span class="ct">A-Z</span>{html.escape(c)}</th>' for i, c in enumerate(cols)) + '</tr>'
    body = []
    for i, r in enumerate(rows[:max_rows]):
        tds = []
        for v in r:
            cls = 'null' if v is None else ('num' if _is_num(v) else '')
            s = fmt(v)
            if len(s) > 160:
                s = s[:157] + '...'
            tds.append(f'<td class="{cls}">{html.escape(s)}</td>')
        body.append(f'<tr class="{"sel" if i == 0 else ""}"><td class="rn">{i + 1}</td>{"".join(tds)}</tr>')
    more = '' if len(rows) <= max_rows else f' (показаны первые {max_rows})'
    ms = g.get('ms', 1)
    return (f'<div class="rtabs"><div class="tab act">{html.escape(title)}</div><div class="tab">Output</div><div class="tab">Statistics 1</div></div>'
            f'<div class="gwrap"><table class="grid">{head}{"".join(body)}</table></div>'
            f'<div class="status"><span>{len(rows)} row(s) fetched - {max(ms, 0.4):.0f}ms{more}</span><span>{C.DB_LABEL}</span></div>')


def _out_html(lines):
    txt = html.escape('\n'.join(lines))
    return ('<div class="rtabs"><div class="tab">Results</div><div class="tab act">Output</div></div>'
            '<div class="search">Enter a part of a message to search for here</div>'
            f'<div class="out">{txt}</div>')


def _err_html(e):
    msg = e['msg']
    msg = re.sub(r'^ERROR:\s+', 'ERROR: ', msg)
    txt = f"SQL Error [{e['code']}]: {msg}"
    return ('<div class="rtabs"><div class="tab act">Error</div><div class="tab">Output</div></div>'
            f'<div class="err">{html.escape(txt)}</div>')


def _stats_html(res):
    upd = sum(max(x['rowcount'], 0) for x in res.items if x['kind'] == 'cmd')
    q = len(res.items)
    last = [x for x in res.items if x['kind'] == 'cmd']
    status = last[-1]['status'] if last else ''
    rows = [('Name', 'Value'), ('Queries', str(q)), ('Updated Rows', str(upd)),
            ('Execute time', f'{max(res.elapsed_ms, 1):.0f}ms'), ('Fetch time', '0ms'),
            ('Total time', f'{max(res.elapsed_ms, 1):.0f}ms'), ('Last command', status),
            ('Finish time', dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3])]
    trs = '<tr><th>Name</th><th>Value</th></tr>' + ''.join(f'<tr><td>{a}</td><td>{html.escape(b)}</td></tr>' for a, b in rows[1:])
    return ('<div class="rtabs"><div class="tab">Output</div><div class="tab act">Statistics 1</div></div>'
            f'<table class="grid stats">{trs}</table>')


def result_html(res, show='auto', max_rows=40):
    parts = []
    errs = res.errors
    if show in ('auto', 'grid', 'grids', 'all'):
        grids = res.grids if show in ('grids', 'all') else ([res.last_grid()] if res.last_grid() else [])
        for i, g in enumerate(grids):
            parts.append(_grid_html(g, max_rows, f'Results {i + 1}' if len(grids) > 1 else (g['sql'].split()[0].lower() in ('explain',) and 'QUERY PLAN' or 'Results 1')))
    if show in ('auto', 'msg', 'all', 'grids') and res.notices:
        parts.append(_out_html([re.sub(r'^NOTICE:\s+', '', n) for n in res.notices]))
    if errs:
        parts.append(_err_html(errs[0]))
    if not parts:
        parts.append(_stats_html(res))
    return '<div class="splitter"></div>'.join(parts)


def page(inner):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div id="shot">{inner}</div></body></html>'


class Shots:
    """Копит HTML-страницы, затем одним прогоном Chromium превращает их в PNG."""

    def __init__(self, outdir):
        self.outdir = outdir
        os.makedirs(outdir, exist_ok=True)
        self.jobs = []
        self.n = 0

    def add(self, inner, name=None):
        self.n += 1
        base = os.path.join(self.outdir, f'{self.n:04d}' + (f'_{name}' if name else ''))
        with open(base + '.html', 'w', encoding='utf-8') as f:
            f.write(page(inner))
        self.jobs.append(dict(html=base + '.html', png=base + '.png'))
        return base + '.png'

    def code(self, code, title='Script', lang='sql', label=None):
        return self.add(_tabs(title, label) + _code_html(code, lang))

    def result(self, res, show='auto', max_rows=40):
        return self.add(result_html(res, show, max_rows))

    def both(self, code, res, title='Script', show='auto', max_rows=40, label=None):
        return self.add(_tabs(title, label) + _code_html(code) + '<div class="splitter"></div>' + result_html(res, show, max_rows))

    def terminal(self, text, title='psql'):
        return self.add(f'<div class="ttl">{html.escape(title)}</div><div class="term">{html.escape(text)}</div>')

    def raw(self, inner):
        return self.add(inner)

    def render(self):
        man = os.path.join(self.outdir, 'manifest.json')
        with open(man, 'w') as f:
            json.dump(self.jobs, f)
        subprocess.run(['node', os.path.join(os.path.dirname(__file__), 'render.js'), man], check=True)
        for j in self.jobs:   # палитра 256 цветов: тёмный интерфейс почти не теряет качества, файлы в разы меньше
            im = Image.open(j['png']).convert('RGB')
            im.quantize(256, method=Image.Quantize.FASTOCTREE).save(j['png'], optimize=True)
        self.jobs = []

# --------------------------------------------------------------------------
# DOCX
# --------------------------------------------------------------------------
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, Emu
from PIL import Image


def _set_par_text(p, text):
    runs = p.runs
    if not runs:
        p.add_run(text); return
    runs[0].text = text
    for r in runs[1:]:
        r.text = ''


def _set_cell(cell, text):
    for p in cell.paragraphs:
        if p.text.strip():
            _set_par_text(p, text)
            return


class Report:
    def __init__(self, title_line, work_line, teacher, date_text):
        self.doc = Document(C.TEMPLATE)
        d = self.doc
        for p in d.paragraphs:
            if p.text.startswith('ОТЧЕТ ПО'):
                _set_par_text(p, title_line)
            elif p.text.startswith('Практическая работа'):
                _set_par_text(p, work_line)
        t = d.tables[1]
        _set_cell(t.rows[0].cells[1], f'{C.GROUP} {C.STUDENT}')
        _set_cell(t.rows[1].cells[1], teacher)
        seen = set()
        for c in t.rows[2].cells[1:]:
            if id(c._tc) in seen:
                continue
            seen.add(id(c._tc))
            _set_cell(c, date_text)
        self.fig = 0
        self.fig_style = 'att'
        self.tbl = 0
        self._first = True

    # --- базовые элементы
    def _fmt(self, p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True):
        pf = p.paragraph_format
        if self._first:
            pf.page_break_before = True
            self._first = False
        pf.alignment = align
        pf.first_line_indent = Cm(1.25) if indent else None
        pf.line_spacing = 1.5
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)

    def _run(self, p, text, bold=False, size=14, italic=False, mono=False):
        r = p.add_run(text)
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(size)
        name = 'Courier New' if mono else 'Times New Roman'
        r.font.name = name
        r._element.rPr.rFonts.set(qn('w:eastAsia'), name)
        r._element.rPr.rFonts.set(qn('w:cs'), name)
        return r

    def page_break(self):
        p = self.doc.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)

    def h(self, text, center=False):
        p = self.doc.add_paragraph()
        self._fmt(p, WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY, indent=not center)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.keep_with_next = True
        self._rich(p, text, bold=True)

    def p(self, text):
        p = self.doc.add_paragraph()
        self._fmt(p)
        self._rich(p, text)

    def _rich(self, p, text, bold=False):
        # **жирный** и `код` внутри абзаца
        for part in re.split(r'(\*\*[^*]+\*\*|`[^`]+`)', text):
            if not part:
                continue
            if part.startswith('**'):
                self._run(p, part[2:-2], bold=True)
            elif part.startswith('`'):
                self._run(p, part[1:-1], bold=bold, size=12.5, mono=True)
            else:
                self._run(p, part, bold=bold)

    def bullets(self, items, mark='•'):
        for it in items:
            p = self.doc.add_paragraph()
            self._fmt(p)
            self._rich(p, f'{mark} {it}')

    def caption_text(self, text):
        self.fig += 1
        if self.fig_style == 'att':
            return f'Вложение №{self.fig}: {text}'
        return f'Рисунок {self.fig} – {text}'

    def image(self, png, caption):
        im = Image.open(png)
        w_in = im.size[0] / 2 / 96
        h_in = im.size[1] / 2 / 96
        max_w = 16.5 / 2.54
        max_h = 21.0 / 2.54
        scale = min(1.0, max_w / w_in, max_h / h_in)
        if w_in * scale < 9 / 2.54 and w_in < max_w:
            scale = min(max_w / w_in, max_h / h_in, 9 / 2.54 / w_in)
        p = self.doc.add_paragraph()
        self._fmt(p, WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(6)
        p.add_run().add_picture(png, width=Emu(int(w_in * scale * 914400)))
        c = self.doc.add_paragraph()
        self._fmt(c, WD_ALIGN_PARAGRAPH.CENTER, indent=False)
        c.paragraph_format.space_after = Pt(6)
        self._run(c, self.caption_text(caption), size=12)

    def table(self, caption, headers, rows):
        self.tbl += 1
        c = self.doc.add_paragraph()
        self._fmt(c, WD_ALIGN_PARAGRAPH.LEFT, indent=False)
        c.paragraph_format.keep_with_next = True
        self._run(c, f'Таблица №{self.tbl}: {caption}', size=12)
        t = self.doc.add_table(rows=1 + len(rows), cols=len(headers))
        t.style = self.doc.styles['Table Grid']
        for i, hd in enumerate(headers):
            cell = t.rows[0].cells[i]
            cell.paragraphs[0].text = ''
            self._run(cell.paragraphs[0], hd, bold=True, size=12)
        for ri, r in enumerate(rows, 1):
            for ci, v in enumerate(r):
                cell = t.rows[ri].cells[ci]
                self._run(cell.paragraphs[0], str(v), size=12)
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.first_line_indent = None
                    p.paragraph_format.line_spacing = 1.0
        sp = self.doc.add_paragraph()
        self._fmt(sp)

    def save(self, path):
        self.doc.save(path)


def to_pdf(docx_path):
    outdir = os.path.dirname(docx_path)
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', outdir, docx_path],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def er_html(runner, schema='public', exclude=()):
    """Структура БД: карточки таблиц со столбцами, типами, PK и FK (аналог ER-диаграммы DBeaver)."""
    cols = runner.run(f"""
        SELECT c.table_name, c.column_name, c.data_type, c.udt_name, c.ordinal_position
        FROM information_schema.columns c
        JOIN information_schema.tables t ON t.table_name = c.table_name AND t.table_schema = c.table_schema
        WHERE c.table_schema = '{schema}' AND t.table_type = 'BASE TABLE'
        ORDER BY c.table_name, c.ordinal_position""").last_grid()['rows']
    keys = runner.run(f"""
        SELECT cr.relname, a.attname, contype, cf.relname
        FROM pg_constraint con
        JOIN pg_class cr ON cr.oid = con.conrelid
        LEFT JOIN pg_class cf ON cf.oid = con.confrelid
        JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = ANY (con.conkey)
        WHERE con.connamespace = '{schema}'::regnamespace AND contype IN ('p', 'f')""").last_grid()['rows']
    pk = {(t, c) for t, c, k, _ in keys if k == 'p'}
    fk = {(t, c): r for t, c, k, r in keys if k == 'f'}
    tables = {}
    for t, cn, dtp, udt, _ in cols:
        if t in exclude:
            continue
        tables.setdefault(t, []).append((cn, udt if dtp == 'USER-DEFINED' else udt))
    cards = []
    for t, cl in tables.items():
        rows = []
        for cn, tp in cl:
            mark = '🔑' if (t, cn) in pk else ('🔗' if (t, cn) in fk else '')
            ref = f'<span class="ref">→ {fk[(t, cn)]}</span>' if (t, cn) in fk else ''
            rows.append(f'<tr><td class="mk">{mark}</td><td class="cn">{cn}</td><td class="tp">{tp}</td><td>{ref}</td></tr>')
        cards.append(f'<div class="card"><div class="cap">▦ {t}</div><table>{"".join(rows)}</table></div>')
    css = ('<style>.er{display:grid;grid-template-columns:repeat(3,auto);gap:12px;padding:12px;background:#2b2b2b;width:1150px}'
           '.card{border:1px solid #6b8fb5;background:#323538;font-family:"Liberation Sans",sans-serif;font-size:13px;align-self:start}'
           '.cap{background:#3d5a7a;color:#fff;font-weight:bold;padding:4px 8px}'
           '.card table{border-collapse:collapse;width:100%}.card td{padding:1px 6px;color:#ddd;white-space:nowrap}'
           '.mk{width:18px;font-size:11px}.tp{color:#9aa7b4}.ref{color:#e5c07b;font-size:12px}</style>')
    return (f'<div class="tabs"><div class="tab act"><span class="ico"></span>{C.DB_LABEL} – ER Diagram ({schema})</div></div>'
            f'{css}<div class="er">{"".join(cards)}</div>'
            '<div class="legend">🔑 – первичный ключ, 🔗 – внешний ключ (→ таблица-родитель)</div>')
