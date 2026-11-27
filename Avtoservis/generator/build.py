"""Полная сборка: БД -> выполнение практик 1-8 -> скриншоты -> docx/pdf -> zip.

Запуск:  python3 build.py            (нужен локальный PostgreSQL, Chromium/Playwright, LibreOffice)
"""
import importlib
import os
import shutil
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C
import lib

LABELS = {'main': C.DB_LABEL, 'win2': C.DB_LABEL, 'access': 'autoservice_access: postgres',
          'owner': 'autoservice_access: autoservice_owner', 'reader': 'autoservice_access: autoservice_reader',
          'operator': 'autoservice_access: autoservice_operator', 'analyst': 'autoservice_access: autoservice_analyst'}
FOLDERS = {i: os.path.join(C.ROOT, f'Praktika {i}') for i in range(1, 9)}


class Ctx:
    def __init__(self, num, runner, shots):
        self.num = num
        self.R = runner
        self.S = shots
        self.ops = []
        self.sql_parts = []
        self.script_no = 1
        self.meta = {}

    # ---- текст отчёта
    def h(self, t, center=False): self.ops.append(('h', t, center))
    def p(self, t): self.ops.append(('p', t))
    def bullets(self, items, mark='•'): self.ops.append(('b', items, mark))
    def table(self, cap, headers, rows): self.ops.append(('t', cap, headers, rows))
    def page_break(self): self.ops.append(('pb',))
    def img(self, png, cap): self.ops.append(('img', png, cap))

    # ---- SQL
    def add_sql(self, sql, comment=None):
        if comment:
            self.sql_parts.append('-- ' + comment.replace('\n', '\n-- '))
        self.sql_parts.append(sql.strip('\n'))
        self.sql_parts.append('-' * 90)

    def run(self, sql, conn='main', cont=False):
        """Выполнение без отображения (служебные действия)."""
        return self.R.run(sql, conn, cont)

    def q(self, sql, cap_code=None, cap_res=None, cap=None, show='auto', conn='main', cont=False,
          file=True, max_rows=40, title=None, comment=None):
        """Выполнить SQL и добавить скриншоты.
        cap               -> один скриншот «редактор + результат»
        cap_code/cap_res  -> два отдельных скриншота
        """
        sql = sql.strip('\n')
        res = self.R.run(sql, conn, cont)
        if res.errors and not cont and show != 'error_ok':
            print(f'  [P{self.num}] ошибка: {res.errors[0]["msg"].splitlines()[0]}')
        title = title or f'Script-{self.script_no}'
        self.script_no += 1
        sh = 'auto' if show == 'error_ok' else show
        label = LABELS.get(conn, conn)
        if cap:
            self.img(self.S.both(sql, res, title, sh, max_rows, label), cap)
        else:
            if cap_code:
                self.img(self.S.code(sql, title, label=label), cap_code)
            if cap_res:
                self.img(self.S.result(res, sh, max_rows), cap_res)
        if file:
            self.add_sql(sql, comment)
        return res

    def code(self, sql, cap, lang='sql', file=True, title=None):
        sql = sql.strip('\n')
        self.img(self.S.code(sql, title or f'Script-{self.script_no}', lang), cap)
        self.script_no += 1
        if file:
            self.add_sql(sql)

    def result(self, res, cap, show='auto', max_rows=40):
        self.img(self.S.result(res, show, max_rows), cap)

    def terminal(self, text, cap, title='psql'):
        self.img(self.S.terminal(text, title), cap)


def write_ops(rep, ops, fig_style):
    rep.fig_style = fig_style
    for op in ops:
        k = op[0]
        if k == 'h': rep.h(op[1], op[2])
        elif k == 'p': rep.p(op[1])
        elif k == 'b': rep.bullets(op[1], op[2])
        elif k == 't': rep.table(op[1], op[2], op[3])
        elif k == 'pb': rep.page_break()
        elif k == 'img': rep.image(op[1], op[2])


def main():
    os.makedirs(C.BUILD, exist_ok=True)
    shots = lib.Shots(os.path.join(C.BUILD, 'shots'))
    for f in os.listdir(shots.outdir):
        os.remove(os.path.join(shots.outdir, f))

    # 1. Чистая БД
    env = dict(os.environ, PGPASSWORD=C.PG['password'])
    base = ['-h', C.PG['host'], '-U', C.PG['user']]
    subprocess.run(['psql', *base, '-d', 'postgres', '-q', '-c', f'DROP DATABASE IF EXISTS autoservice_access'], env=env)
    for r in ['autoservice_reader', 'autoservice_operator', 'autoservice_analyst', 'autoservice_read',
              'autoservice_write', 'autoservice_report']:
        subprocess.run(['psql', *base, '-d', 'postgres', '-q', '-c', f'DROP ROLE IF EXISTS {r}'], env=env)
    subprocess.run(['psql', *base, '-d', 'postgres', '-q', '-c', 'DROP ROLE IF EXISTS autoservice_owner'], env=env)
    subprocess.run(['psql', *base, '-d', 'postgres', '-q', '-c', f'DROP DATABASE IF EXISTS {C.DB}'], env=env, check=True)
    subprocess.run(['psql', *base, '-d', 'postgres', '-q', '-c', f'CREATE DATABASE {C.DB}'], env=env, check=True)
    subprocess.run(['psql', *base, '-d', C.DB, '-q', '-v', 'ON_ERROR_STOP=1', '-f',
                    os.path.join(FOLDERS[1], 'Tables.sql')], env=env, check=True)

    specs = {'main': dict(dbname=C.DB, **C.PG), 'win2': dict(dbname=C.DB, **C.PG)}
    runner = lib.Runner(specs)

    only = [int(x) for x in sys.argv[1:]] or list(range(1, 9))
    ctxs = {}
    for n in range(1, 9):
        if n > max(only):
            break
        print(f'Практика {n}: выполнение SQL')
        m = importlib.import_module(f'p{n}')
        ctx = Ctx(n, runner, shots)
        m.build(ctx)
        ctxs[n] = (m, ctx)
    runner.close_all()

    print('Рендер скриншотов:', len(shots.jobs))
    shots.render()

    produced = []
    for n, (m, ctx) in ctxs.items():
        if n not in only:
            continue
        folder = FOLDERS[n]
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, m.SQL_FILE), 'w', encoding='utf-8') as f:
            f.write('\n'.join(ctx.sql_parts) + '\n')
        teacher = C.TEACHER_P1 if n == 1 else C.TEACHER
        rep = lib.Report('ОТЧЕТ ПО ПРАКТИЧЕСКОЙ РАБОТЕ', f'Практическая работа № {n}', teacher, C.DATE_BLANK)
        write_ops(rep, ctx.ops, m.FIG_STYLE)
        path = os.path.join(folder, f'{C.FILE_PREFIX}_{m.DOC_NAME}.docx')
        rep.save(path)
        produced.append(path)
        # сводные отчёты по парам (как в примере: №1 и №2, №3 и №4, ...)
        if n % 2 == 0 and (n - 1) in ctxs:
            m1, c1 = ctxs[n - 1]
            rep = lib.Report(f'ОТЧЕТ ПО ПРАКТИЧЕСКИМ РАБОТАМ №{n - 1}-№{n}', f'Практическая работа № {n - 1}-{n}',
                             C.TEACHER, C.DATE_BLANK)
            rep.h(f'Практическая работа №{n - 1}', center=True)
            write_ops(rep, c1.ops, m1.FIG_STYLE)
            rep.page_break()
            rep.h(f'Практическая работа №{n}', center=True)
            rep.fig = 0; rep.tbl = 0
            write_ops(rep, ctx.ops, m.FIG_STYLE)
            path = os.path.join(folder, f'{C.FILE_PREFIX}_Отчёт по практическим работам №{n - 1} и №{n}.docx')
            rep.save(path)
            produced.append(path)

    print('Конвертация в PDF')
    for pth in produced:
        lib.to_pdf(pth)

    if only == list(range(1, 9)):
        z = os.path.join(C.ROOT, 'Отчёты_Автосервис.zip')
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
            for n in range(1, 9):
                folder = FOLDERS[n]
                for fn in sorted(os.listdir(folder)):
                    if fn.endswith(('.docx', '.pdf', '.sql')):
                        zf.write(os.path.join(folder, fn), f'Praktika {n}/{fn}')
        print('ZIP:', z)


if __name__ == '__main__':
    main()
