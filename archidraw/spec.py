# -*- coding: utf-8 -*-
"""Словарь ArchiMate 3.2: типы элементов, связи, цвета, метрики шрифта."""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# --- слои -----------------------------------------------------------------
# fill — элемент-лист, box — чёрный ящик (есть код), tint — контейнер, tint2 — контейнер в контейнере
LAYERS = {
    "motivation": dict(fill="#DAD9F7", box="#B7B1EE", tint="#F3F2FD", tint2="#E9E8FA", stroke="#6257B5"),
    "strategy": dict(fill="#F8DFA6", box="#EFC160", tint="#FEF8E9", tint2="#FCEFCF", stroke="#A8761A"),
    "business": dict(fill="#FFF2A3", box="#F5DC4E", tint="#FFFCEB", tint2="#FFF8D2", stroke="#B08F12"),
    "application": dict(fill="#BFEBF5", box="#7CCFE4", tint="#F0FAFD", tint2="#DFF4FA", stroke="#1F7F96"),
    "technology": dict(fill="#C6EBC4", box="#8FD48B", tint="#F1FAF0", tint2="#E1F4DF", stroke="#36803F"),
    "implementation": dict(fill="#FBD5D5", box="#F2A6A6", tint="#FEF3F3", tint2="#FCE6E6", stroke="#A94A4A"),
    "other": dict(fill="#EDEDED", box="#CFCFCF", tint="#FAFAFA", tint2="#F4F4F4", stroke="#8A8A8A"),
}

# мотивационный слой одноцветный: разводим типы оттенком
TYPE_FILL = {
    "stakeholder": "#EBD9F3", "driver": "#D6E1F8", "assess": "#E4E6EE", "goal": "#CBC6F6",
    "outcome": "#CFE6F3", "req": "#E3DFFB", "constraint": "#F6DCE3", "principle": "#DCD0EF",
}

# код: (концепт ArchiMate, русское имя, слой, appType, форма)
TYPES = {
    "stakeholder": ("Stakeholder", "Заинтересованная сторона", "motivation", "role", "oct"),
    "driver": ("Driver", "Движущая сила", "motivation", "driver", "oct"),
    "assess": ("Assessment", "Оценка", "motivation", "assess", "oct"),
    "goal": ("Goal", "Цель", "motivation", "goal", "oct"),
    "outcome": ("Outcome", "Результат", "motivation", "outcome", "oct"),
    "principle": ("Principle", "Принцип", "motivation", "principle", "oct"),
    "req": ("Requirement", "Требование", "motivation", "requirement", "oct"),
    "constraint": ("Constraint", "Ограничение", "motivation", "constraint", "oct"),
    "value": ("Value", "Ценность", "motivation", "amValue", "oct"),
    "meaning": ("Meaning", "Смысл", "motivation", "meaning", "oct"),

    "capability": ("Capability", "Способность", "strategy", "capability", "rounded"),
    "course": ("CourseOfAction", "Направление действий", "strategy", "course", "rounded"),
    "resource": ("Resource", "Ресурс", "strategy", "resource", "square"),
    "vstream": ("ValueStream", "Поток ценности", "strategy", "valueStream", "rounded"),

    "b.actor": ("BusinessActor", "Бизнес-актор", "business", "actor", "square"),
    "b.role": ("BusinessRole", "Бизнес-роль", "business", "role", "square"),
    "b.collab": ("BusinessCollaboration", "Бизнес-коллаборация", "business", "collab", "square"),
    "b.iface": ("BusinessInterface", "Бизнес-интерфейс", "business", "interface", "square"),
    "b.proc": ("BusinessProcess", "Бизнес-процесс", "business", "proc", "rounded"),
    "b.func": ("BusinessFunction", "Бизнес-функция", "business", "func", "rounded"),
    "b.inter": ("BusinessInteraction", "Бизнес-взаимодействие", "business", "interaction", "rounded"),
    "b.event": ("BusinessEvent", "Бизнес-событие", "business", "event", "rounded"),
    "b.serv": ("BusinessService", "Бизнес-сервис", "business", "serv", "rounded"),
    "b.obj": ("BusinessObject", "Бизнес-объект", "business", "passive", "square"),
    "contract": ("Contract", "Контракт", "business", "contract", "square"),
    "repr": ("Representation", "Представление", "business", "representation", "square"),
    "product": ("Product", "Продукт", "business", "product", "square"),

    "a.comp": ("ApplicationComponent", "Компонент приложения", "application", "comp", "square"),
    "a.collab": ("ApplicationCollaboration", "Коллаборация приложений", "application", "collab", "square"),
    "a.iface": ("ApplicationInterface", "Интерфейс приложения", "application", "interface", "square"),
    "a.func": ("ApplicationFunction", "Функция приложения", "application", "func", "rounded"),
    "a.inter": ("ApplicationInteraction", "Взаимодействие приложений", "application", "interaction", "rounded"),
    "a.proc": ("ApplicationProcess", "Процесс приложения", "application", "proc", "rounded"),
    "a.event": ("ApplicationEvent", "Событие приложения", "application", "event", "rounded"),
    "a.serv": ("ApplicationService", "Сервис приложения", "application", "serv", "rounded"),
    "a.data": ("DataObject", "Объект данных", "application", "passive", "square"),

    "t.node": ("Node", "Узел", "technology", "node", "square"),
    "t.device": ("Device", "Устройство", "technology", "device", "square"),
    "t.sys": ("SystemSoftware", "Системное ПО", "technology", "sysSw", "square"),
    "t.collab": ("TechnologyCollaboration", "Технологическая коллаборация", "technology", "collab", "square"),
    "t.iface": ("TechnologyInterface", "Технологический интерфейс", "technology", "interface", "square"),
    "t.path": ("Path", "Путь", "technology", "path", "square"),
    "t.net": ("CommunicationNetwork", "Сеть связи", "technology", "netw", "square"),
    "t.func": ("TechnologyFunction", "Технологическая функция", "technology", "func", "rounded"),
    "t.proc": ("TechnologyProcess", "Технологический процесс", "technology", "proc", "rounded"),
    "t.inter": ("TechnologyInteraction", "Технологическое взаимодействие", "technology", "interaction", "rounded"),
    "t.event": ("TechnologyEvent", "Технологическое событие", "technology", "event", "rounded"),
    "t.serv": ("TechnologyService", "Технологический сервис", "technology", "serv", "rounded"),
    "artifact": ("Artifact", "Артефакт", "technology", "artifact", "square"),
    "equip": ("Equipment", "Оборудование", "technology", "equipment", "square"),
    "facility": ("Facility", "Помещение", "technology", "facility", "square"),
    "distnet": ("DistributionNetwork", "Распределительная сеть", "technology", "distribution", "square"),
    "material": ("Material", "Материал", "technology", "material", "square"),

    "plateau": ("Plateau", "Плато", "implementation", "plateau", "square"),
    "work": ("WorkPackage", "Пакет работ", "implementation", "workPackage", "rounded"),
    "gap": ("Gap", "Разрыв", "implementation", "gap", "square"),
    "deliv": ("Deliverable", "Поставка", "implementation", "deliverable", "square"),

    "location": ("Location", "Местоположение", "other", "location", "square"),
    "group": ("Grouping", "Группировка", "other", "grouping", "square"),
}

# --- связи ----------------------------------------------------------------
# знак: (имя, рус. имя, буква в таблице допустимости, стиль draw.io)
_DOT = "dashed=1;dashPattern=1 3;"
RELS = {
    "*--": ("Composition", "Композиция", "c",
            "startArrow=diamondThin;startFill=1;startSize=13;endArrow=none;"),
    "o--": ("Aggregation", "Агрегация", "g",
            "startArrow=diamondThin;startFill=0;startSize=13;endArrow=none;"),
    "@->": ("Assignment", "Назначение", "i",
            "startArrow=oval;startFill=1;startSize=6;endArrow=block;endFill=1;endSize=7;"),
    "..|>": ("Realization", "Реализация", "r",
             "endArrow=block;endFill=0;endSize=9;dashed=1;dashPattern=5 4;"),
    "=>": ("Serving", "Обслуживание", "v", "endArrow=open;endFill=0;endSize=9;"),
    "..>": ("Access", "Доступ (запись)", "a", _DOT + "endArrow=open;endFill=0;endSize=7;"),
    "<..": ("Access", "Доступ (чтение)", "a", _DOT + "startArrow=open;startFill=0;startSize=7;endArrow=none;"),
    "<..>": ("Access", "Доступ (чтение и запись)", "a",
             _DOT + "startArrow=open;startFill=0;startSize=7;endArrow=open;endFill=0;endSize=7;"),
    "+>": ("Influence", "Влияние", "n", "endArrow=open;endFill=0;endSize=9;dashed=1;dashPattern=7 4;"),
    "->": ("Triggering", "Запуск", "t", "endArrow=block;endFill=1;endSize=8;"),
    "~>": ("Flow", "Поток", "f", "endArrow=block;endFill=1;endSize=8;dashed=1;dashPattern=7 4;"),
    "--|>": ("Specialization", "Специализация", "s", "endArrow=block;endFill=0;endSize=10;"),
    "--": ("Association", "Ассоциация", "o", "endArrow=none;"),
}
REL_SIGNS = sorted(RELS, key=len, reverse=True)

_M = json.load(open(os.path.join(DATA, "relations_3_2.json"), encoding="utf-8"))["matrix"]
LETTER = {v[2]: v for v in RELS.values()}


def allowed(src_type, dst_type, letter):
    """Допустима ли связь по таблице Appendix B спецификации 3.2."""
    a, b = TYPES[src_type][0], TYPES[dst_type][0]
    return letter in _M.get(a, {}).get(b, "")


def allowed_letters(src_type, dst_type):
    return _M.get(TYPES[src_type][0], {}).get(TYPES[dst_type][0], "")


# --- метрики шрифта (Liberation Sans = Arial = Helvetica) ------------------
_F = json.load(open(os.path.join(DATA, "fontmetrics.json"), encoding="utf-8"))
FONT = "Helvetica"


def text_w(s, size, bold=False):
    f = _F["b" if bold else "r"]
    return sum(f.get(c, 600) for c in s) * size / 1000.0


def wrap(s, width, size, bold=False):
    """Перенос по словам; «\\n» — принудительный перенос."""
    out = []
    for para in s.replace("\\n", "\n").split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if cur and text_w(t, size, bold) > width:
                out.append(cur)
                cur = w
            else:
                cur = t
        out.append(cur)
    return out


# Состояние элемента {st=…}: код → (подпись в легенде, цвет рамки). Без отметки — работает.
STATES = {
    "flag": ("выключено, включается настройкой", "#B4541A"),
    "bench": ("работает на стендах, к интерфейсу не подключено", "#2F5FB3"),
    "test": ("написано и проверено тестами, в работе не вызывается", "#6B7280"),
    "off": ("есть в коде, сейчас не запускается", "#A3303A"),
}
