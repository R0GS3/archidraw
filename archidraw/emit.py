# -*- coding: utf-8 -*-
"""Запись .drawio: стенсил mxgraph.archimate3, вложенные ячейки, связи."""
from html import escape
from xml.sax.saxutils import quoteattr

from .codes import is_trace
from .layout import FD, FS, FT
from .route import FL
from .spec import FONT, LAYERS, RELS, STATES, TYPE_FILL, TYPES, text_w

INK, MUTE, LINE = "#1B1F2A", "#4B5160", "#4A5061"
RESULT = "#A3320B"            # строка «что вышло на примере»
TRACE = "#C2187A"             # трассировка между схемами


def _lines(ls, size, bold=False, color=None):
    t = "<br>".join(escape(s) for s in ls)
    st = f"font-size:{size}px;" + (f"color:{color};" if color else "")
    tag = "b" if bold else "span"
    return f'<{tag} style="{st}">{t}</{tag}>'


def _label(n):
    if n.kind == "note":
        return _lines(n.dlines, FD, color=MUTE)
    s = _lines(n.lines, FT if n.children else FS, True)
    if n.dlines:
        s += "<br>" + _lines(n.dlines, FD, color="#353B48")
    if n.rlines:
        s += "<br>" + _lines(n.rlines, FD, not n.children, RESULT)
    if n.tlines:
        s += "<br>" + _lines(n.tlines, FD, True, TRACE)
    return s


def _depth(n):
    return sum(1 for c in n.chain() if c.kind != "group")


def node_fill(n):
    if n.kind == "note":
        return "#FFFFFF"
    if n.kind == "group":
        return n.attrs.get("fill", "#FBFBFC")
    lay = LAYERS[TYPES[n.kind][2]]
    if n.children:
        return lay["tint"] if _depth(n) % 2 == 0 else lay["tint2"]
    if n.code:
        return lay["box"]
    return TYPE_FILL.get(n.kind, lay["fill"])


def bg_at(sheet, x, y):
    """Цвет фона под точкой — подложка подписи не должна выделяться."""
    best = "#FFFFFF"
    for b in sheet.root.boxes():
        if b.children and b.x < x < b.x + b.w and b.y < y < b.y + b.h:
            best = node_fill(b)
    return best


def _style(n):
    if n.kind == "note":
        return (f"shape=note;size=12;html=1;whiteSpace=wrap;fillColor=#FFFFFF;strokeColor=#A9AEBB;"
                f"align=left;verticalAlign=middle;spacingLeft=8;spacingRight=6;fontFamily={FONT};")
    _, _, lay, app, form = TYPES[n.kind]
    c = LAYERS[lay]
    s = (f"shape=mxgraph.archimate3.application;appType={app};archiType={form};html=1;"
         f"outlineConnect=0;whiteSpace=wrap;fillColor={node_fill(n)};strokeColor={c['stroke']};"
         f"fontColor={INK};fontFamily={FONT};")
    if n.kind == "group":
        s += "dashed=1;dashPattern=6 4;strokeColor=#7C8496;"
    if n.children:
        s += ("container=1;collapsible=0;recursiveResize=0;verticalAlign=top;align=left;"
              "spacingLeft=10;spacingTop=5;strokeWidth=1.3;")
    else:
        s += "verticalAlign=middle;align=center;strokeWidth=1.2;"
        if len(n.lines) + len(n.dlines) + len(n.rlines) > 1 and n.kind != "group":
            s += "spacingTop=1;"
    if n.code and not n.children:
        s += "strokeWidth=2.6;"
    if n.attrs.get("hot"):
        s += "strokeWidth=2.6;"
    if n.attrs.get("st"):
        s += _state(n.attrs["st"])
    return s


def _state(st):
    return f"dashed=1;dashPattern=5 3;strokeWidth=2;strokeColor={STATES[st][1]};"


class Emitter:
    def __init__(self, sheet, prefix, near=()):
        self.s, self.p, self.out, self.near = sheet, prefix, [], near
        self.links = []                  # (место, код) — для кликов в PDF

    def cell(self, cid, value, style, x, y, w, h, parent="1", link=""):
        geo = f'<mxGeometry x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" as="geometry"/></mxCell>'
        if link:                         # клик по чёрному ящику открывает его схему
            self.out.append(f'<UserObject id={quoteattr(cid)} label={quoteattr(value)} link={quoteattr(link)}>'
                            f'<mxCell style={quoteattr(style)} vertex="1" parent={quoteattr(parent)}>{geo}</UserObject>')
            return
        self.out.append(
            f'<mxCell id={quoteattr(cid)} value={quoteattr(value)} style={quoteattr(style)} '
            f'vertex="1" parent={quoteattr(parent)}>{geo}')

    def nid(self, n):
        return f"{self.p}-{n.id or 'n%d' % n.line}"

    def sheet(self, width):
        s = self.s
        tw = width - 40
        self.text("title", f"<b>{escape((s.num + '  ' + s.title).strip())}</b>", 40, 22, tw, 30, 21, INK)
        if s.lead:
            self.text("lead", escape(s.lead), 40, 54, tw, 22, 13, MUTE)
        if s.nav:
            self.text("nav", escape(s.nav), 40, 82, tw, 20, 12, TRACE)
        for n in s.root.boxes():
            o = n.owner()
            ox, oy = (o.x, o.y) if o else (0, 0)
            self.cell(self.nid(n), _label(n), _style(n), n.x - ox, n.y - oy, n.w, n.h,
                      self.nid(o) if o else "1", page_id(go) if (go := self.target(n)) in self.near else "")
            if go:
                self.links.append(([n.x - 40, n.y - 22, n.w, n.h], go))   # от угла заголовка листа
        for e in s.edges:
            if e.path:
                self.edge(e)

    def target(self, n):
        """Куда ведёт клик по блоку: его собственная схема либо метка «см.»."""
        if n.code and not n.children:
            return n.code
        return n.to[0] if n.to and not n.children else ""

    def text(self, cid, html, x, y, w, h, size, color, align="left"):
        self.cell(f"{self.p}-{cid}", html,
                  f"text;html=1;align={align};verticalAlign=middle;whiteSpace=wrap;overflow=visible;"
                  f"fontSize={size};fontColor={color};fontFamily={FONT};spacing=0;", x, y, w, h)

    def edge(self, e):
        s, col, wd = self.s, LINE, 1.3
        if e.attrs.get("f"):
            col, wd = s.flows[e.attrs["f"]][1], 2.2
        if e.attrs.get("c"):
            col = "#" + e.attrs["c"]
        trace = is_trace(s, e)
        if trace:
            col, wd = TRACE, 2.2
        src, dst, path, st = e.src, e.dst, e.path, RELS[e.sign][3]
        # Пунктирный общий ствол: чтобы штрихи всех ветвей совпали, связка
        # с общей целью рисуется от цели к источникам (стрелка — в начале).
        rev = e.bundle and "dashed=1" in st and len({id(x.dst) for x in s.edges if x.bundle == e.bundle}) == 1
        if rev:
            src, dst, path = dst, src, path[::-1]
            st = _flip(st)
        (ax, ay), (bx, by) = path[0], path[-1]
        st += (f"edgeStyle=orthogonalEdgeStyle;html=1;rounded=1;arcSize=8;jumpStyle=arc;jumpSize=7;"
               f"strokeColor={col};strokeWidth={wd};fontFamily={FONT};"
               f"exitX={(ax - src.x) / src.w:.5f};exitY={(ay - src.y) / src.h:.5f};exitDx=0;exitDy=0;exitPerimeter=0;"
               f"entryX={(bx - dst.x) / dst.w:.5f};entryY={(by - dst.y) / dst.h:.5f};entryDx=0;entryDy=0;entryPerimeter=0;")
        pts = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in path[1:-1])
        eid = f"{self.p}-e{e.idx}"
        self.out.append(
            f'<mxCell id="{eid}" style={quoteattr(st)} edge="1" parent="1" source={quoteattr(self.nid(src))} '
            f'target={quoteattr(self.nid(dst))}><mxGeometry relative="1" as="geometry">'
            f'<Array as="points">{pts}</Array></mxGeometry></mxCell>')
        if e.label_pos:
            x, y, w, h = e.label_pos
            rel = e.label_rel if not rev else 1 - e.label_rel
            bg = bg_at(s, x + w / 2, y + h / 2)
            fc = col if e.attrs.get("f") or trace else "#2B303C"
            v = "<br>".join(escape(t) for t in e.label_lines)
            if len(e.label) == 1:                    # знак влияния + / −
                v = f'<b style="font-size:15px">{v}</b>'
            self.out.append(
                f'<mxCell id="{eid}l" value={quoteattr(v)} style="edgeLabel;html=1;align=center;'
                f'verticalAlign=middle;resizable=0;labelBackgroundColor={bg};fontSize={FL};fontColor={fc};'
                f'fontFamily={FONT};" vertex="1" connectable="0" parent="{eid}"><mxGeometry '
                f'x="{2 * rel - 1:.4f}" relative="1" as="geometry"><mxPoint as="offset"/></mxGeometry></mxCell>')

    # --- легенда ----------------------------------------------------------
    def legend(self, x0, y0, width):
        s = self.s
        kinds, signs = [], []
        for n in s.root.boxes():
            if n.is_el and n.kind not in kinds:
                kinds.append(n.kind)
        order = list(TYPES)
        kinds.sort(key=order.index)
        for e in s.edges:
            if e.sign not in signs and not e.attrs.get("hide"):
                signs.append(e.sign)
        signs.sort(key=list(RELS).index)
        items = [("b", None, "чёрный ящик: раскрыт на схеме с этим кодом")] * any(
            n.code and not n.children for n in s.root.boxes()) + \
                [("t", None, "трассировка: связь продолжается на схеме с этим кодом")] * any(
                    is_trace(s, e) and not e.attrs.get("hide") for e in s.edges) + \
                [("u", None, "см. код — подробнее на этой схеме")] * any(n.to for n in s.root.boxes()) + \
                [("k", k, TYPES[k][1]) for k in kinds] + [("r", r, RELS[r][1]) for r in signs] + \
                [("f", f, s.flows[f][0]) for f in s.flows]
        used = {n.attrs.get("st") for n in s.root.boxes()}
        items += [("s", k, STATES[k][0]) for k in STATES if k in used]
        if any(n.result for n in s.root.boxes()):
            items.append(("x", None, "красным — что вышло на этой фразе"))
        x, y = x0, y0 + 14
        self.cell(f"{self.p}-lgl", "", "line;strokeWidth=1;strokeColor=#C9CDD6;html=1;", x0, y0, width, 4)
        for i, (t, k, name) in enumerate(items):
            iw = 0 if t in "xu" else 34 if t in "ksb" else 48
            need = iw + text_w(name, 11) + 24
            if x + need > x0 + width:
                x, y = x0, y + 28
            cid = f"{self.p}-lg{i}"
            if t == "k":
                _, _, lay, app, form = TYPES[k]
                c = LAYERS[lay]
                self.cell(cid, "", f"shape=mxgraph.archimate3.application;appType={app};archiType={form};"
                          f"html=1;fillColor={TYPE_FILL.get(k, c['fill'])};strokeColor={c['stroke']};" +
                          ("dashed=1;" if k == "group" else ""), x, y, 28, 22)
            elif t == "s":
                self.cell(cid, "", "rounded=0;html=1;fillColor=#FFFFFF;" + _state(k), x, y + 2, 26, 18)
            elif t == "b":
                box = next(n for n in s.root.boxes() if n.code and not n.children)
                self.cell(cid, "", f"rounded=0;html=1;fillColor={node_fill(box)};strokeWidth=2.6;"
                          f"strokeColor={LAYERS[TYPES[box.kind][2]]['stroke']};", x, y + 2, 26, 18)
            elif t not in "xu":
                st = RELS[k][3] if t == "r" else "endArrow=block;endFill=1;endSize=8;"
                col, wd = (LINE, 1.3) if t == "r" else (TRACE, 2.2) if t == "t" else (s.flows[k][1], 2.2)
                self.out.append(
                    f'<mxCell id="{cid}" style="{st}html=1;strokeColor={col};strokeWidth={wd};" edge="1" '
                    f'parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{x}" y="{y + 11}" '
                    f'as="sourcePoint"/><mxPoint x="{x + 40}" y="{y + 11}" as="targetPoint"/></mxGeometry></mxCell>')
            self.text(f"lgt{i}", escape(name), x + iw, y, text_w(name, 11) + 10, 22, 11, RESULT if t == "x" else TRACE if t == "u" else MUTE)
            x += need
        return y + 22


def _flip(st):
    d = [kv.partition("=")[::2] for kv in st.split(";") if kv]
    sw = {"start": "end", "end": "start"}
    out = []
    for k, v in d:
        for a, b in sw.items():
            if k in (a + "Arrow", a + "Fill", a + "Size"):
                k = b + k[len(a):]
                break
        out.append(f"{k}={v}")
    if not any(o.startswith("endArrow") for o in out):
        out.append("endArrow=none")
    return ";".join(out) + ";"


def page_id(num):
    return "data:page/id," + pid(num)


def pid(num):
    return "s" + num.replace(".", "_")


def diagram_xml(sheet, width, height, near=()):
    """near — коды листов того же .drawio: только на них draw.io умеет ссылаться."""
    p = pid(sheet.num)
    em = Emitter(sheet, p, near)
    em.sheet(width)
    bottom = em.legend(40, height + 34, width - 40)
    w, h = width + 40, bottom + 24
    sheet.size, sheet.links = (w, h), em.links
    name = f"{sheet.num} {sheet.title}"
    return (f'<diagram id="{p}" name={quoteattr(name)}><mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{w:g}" '
            f'pageHeight="{h:g}" background="#FFFFFF" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            + "".join(em.out) + "</root></mxGraphModel></diagram>")


def write(path, diagrams):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write('<mxfile host="archidraw" type="device">\n' + "\n".join(diagrams) + "\n</mxfile>\n")
