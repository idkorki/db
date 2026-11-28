"""Настройки генерации. Поменяйте ФИО/группу/преподавателя и перезапустите build.py."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # папка Avtoservis
REPO = os.path.dirname(ROOT)
TEMPLATE = os.path.join(REPO, 'Алексеев_ЯО_Отчёт по практическим работам №n шаблон.docx')

STUDENT = 'Новиков Александр Алексеевич'
GROUP = 'ИКБО-XX-24'
FILE_PREFIX = 'Новиков_АА'                        # префикс имён файлов отчётов
TEACHER_P1 = 'Брайловский Андрей Валерьевич'
TEACHER = 'Черняускас Владислав Витаутович'
DATE_BLANK = '«___» ____________ 2026 г.'

DB = 'autoservice'
DB_LABEL = 'autoservice'
PG = dict(host='localhost', port=5432, user='postgres', password='postgres')

BUILD = os.environ.get('BUILD_DIR', '/tmp/autoservice_build')
