"""Stage 4 - the diagrams, drawn before the event logic (lecture 6, five-step method,
step 3 "events" and step 5 "flowcharts").

Run: python src/stage4_diagrams.py
Needs the Graphviz program 'dot' (already installed in Colab) and the package cairosvg.
Output in notes/stage4_figures/:
    event_graph.png          - Event Graph (English, names = EVENT_ORDER in model.py)
    main_loop.png            - flowchart of the main loop
    flow_private_arrival.png - handling of private_arrival
    flow_repair_end.png      - handling of repair_end
    flow_qa_end.png          - handling of qa_end
    flow_start_service.png   - handling of start_service (extra, the hub event)

Event Graph notation of the formula sheet ("tarshim igulim") and lectures 6-7:
    circle           = event
    solid arrow      = creation: the event can schedule the other one, after some time
    dashed arrow     = immediate creation: no time passes (time between them is 0)
    zigzag arrow     = initial events, put in the calendar before the run starts
"""
import os
import re
import subprocess
import cairosvg

OUT = os.path.join(os.path.dirname(__file__), "..", "notes", "stage4_figures")

# ---------------------------------------------------------------- event graph
INIT = [  # (event, label) - first entries of the calendar
    ("private_arrival", "first\\narrival"),
    ("crate_arrival", "t = 30"),
    ("shipment", "t = 60"),
    ("close", "t = 480"),
]
CREATE = [  # (from, to, label) - solid arrow, scheduled after a delay
    ("private_arrival", "private_arrival", "next arrival < 420"),
    ("private_arrival", "intake_renege", "20 / 14 min"),
    ("crate_arrival", "crate_arrival", "+60, up to 390"),
    ("shipment", "shipment", "+60, up to 480"),
    ("start_service", "intake_end", "U(1,3)"),
    ("start_service", "diagnosis_end", "Exp(0.2293)"),
    ("start_service", "repair_end", "f_R / N(21.62, 4.88)\n(x0.6 repeat)"),
    ("start_service", "qa_end", "f_Q"),
    ("start_service", "packing_end", "N(2.5, 0.5)"),
    ("start_service", "delivery_end", "U(1,2.5)"),
    ("start_service", "break_end", "unblocked tech.\n6 repairs: 10 min"),
    ("repair_end", "break_end", "6 repairs,\nnot blocked: 10 min"),
    ("packing_end", "pickup_arrival", "private: U(10,25)"),
    ("pickup_arrival", "pickup_renege", "15 min"),
    ("pickup_renege", "pickup_arrival", "still waiting,\nsame visit: 30 min"),
]
IMMEDIATE = [  # (from, to, label) - dashed arrow, scheduled for the same time
    ("private_arrival", "start_service", ""),
    ("crate_arrival", "start_service", ""),
    ("intake_end", "start_service", ""),
    ("diagnosis_end", "start_service", ""),
    ("repair_end", "start_service", ""),
    ("break_end", "start_service", ""),
    ("qa_end", "start_service", ""),
    ("packing_end", "start_service", ""),
    ("pickup_arrival", "start_service", ""),
    ("delivery_end", "start_service", ""),
    ("start_service", "start_service", "unblocked\ntech. free"),
]


def event_names():
    """All events drawn in the Event Graph."""
    names = set()
    for a, _ in INIT:
        names.add(a)
    for a, b, _ in CREATE + IMMEDIATE:
        names.update([a, b])
    return names


def event_graph_dot():
    lines = [
        "digraph EventGraph {",
        '  graph [rankdir=LR, nodesep=0.45, ranksep=0.9, pad=0.3, bgcolor="white",'
        ' fontname="DejaVu Sans", label="Event Graph - Fix before the Fest (group 29)",'
        ' labelloc=t, fontsize=20];',
        '  node [shape=circle, fixedsize=true, width=1.6, fontname="DejaVu Sans",'
        ' fontsize=12, style=filled, fillcolor="#E8F1FB", color="#2B4C7E", penwidth=1.6];',
        '  edge [fontname="DejaVu Sans", fontsize=10, color="#333333", arrowsize=0.8];',
        '  start_service [fillcolor="#FFF4D6", color="#B07A00"];',
        '  close [fillcolor="#F8D7DA", color="#C0392B"];',
    ]
    for i, (b, label) in enumerate(INIT):
        lines.append(f'  init_{i} [shape=plaintext, fixedsize=false, style="", label="{label}"];')
        lines.append(f'  init_{i} -> {b} [penwidth=1.6];')
    for a, b, label in CREATE:
        lines.append(f'  {a} -> {b} [label="{label}", penwidth=1.8];')
    for a, b, label in IMMEDIATE:
        lines.append(f'  {a} -> {b} [label="{label}", penwidth=1.4, style=dashed];')
    # legend, drawn with the same three arrow kinds
    lines += [
        "  subgraph cluster_legend {",
        '    label="Legend"; fontsize=13; color="#999999"; style=rounded;',
        '    node [shape=plaintext, fixedsize=false, style="", fontsize=11];',
        '    la1 [label=""]; lb1 [label="creation (after a delay)"];',
        '    la2 [label=""]; lb2 [label="immediate creation (no time passes)"];',
        '    init_leg [shape=point, width=0.01, style=invis]; lb3 [label="initial event"];',
        "    la1 -> lb1 [penwidth=1.8]; la2 -> lb2 [penwidth=1.4, style=dashed];",
        "    init_leg -> lb3 [penwidth=1.6];",
        "  }",
        "}",
    ]
    return "\n".join(lines)


def zigzag(x0, y0, x1, y1, n=8, amp=4.0):
    """Points of a zigzag line from (x0,y0) to (x1,y1); last part straight."""
    dx, dy = x1 - x0, y1 - y0
    length = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / length, dy / length          # unit vector along the line
    px, py = -uy, ux                           # unit vector across the line
    pts = [(x0, y0)]
    for k in range(1, n):
        t = k / n * 0.85
        side = amp if k % 2 else -amp
        pts.append((x0 + dx * t + px * side, y0 + dy * t + py * side))
    pts.append((x1, y1))
    return "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in pts)


def make_zigzag(svg):
    """Graphviz has no zigzag edge, so the initial edges are redrawn in the SVG."""
    def fix(match):
        block = match.group(0)
        path = re.search(r' d="([^"]+)"', block).group(1)
        nums = [float(v) for v in re.findall(r"-?\d+\.?\d*", path)]
        x0, y0, x1, y1 = nums[0], nums[1], nums[-2], nums[-1]
        return block.replace(path, zigzag(x0, y0, x1, y1))
    pattern = r'<g id="edge\d+" class="edge">\s*<title>init_\w+&#45;&gt;\w+</title>.*?</g>'
    return re.sub(pattern, fix, svg, flags=re.S)


def draw_event_graph():
    svg = subprocess.run(["dot", "-Tsvg"], input=event_graph_dot(), text=True,
                         capture_output=True, check=True).stdout
    svg = make_zigzag(svg)
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(OUT, "event_graph.png"),
                     scale=2.0, background_color="white")


# ---------------------------------------------------------------- flowcharts
HEADER = """digraph F {
  graph [rankdir=TB, nodesep=0.35, ranksep=0.32, fontname="DejaVu Sans", bgcolor="white",
         pad=0.3, labelloc=t, fontsize=18, label="%s"];
  node  [fontname="DejaVu Sans", fontsize=13, shape=box, style="rounded,filled",
         fillcolor="#E8F1FB", color="#4A90D9", penwidth=1.4, margin="0.18,0.08"];
  edge  [fontname="DejaVu Sans", fontsize=12, color="#555555", arrowsize=0.7];
"""
STYLE = {  # node kinds used in all flowcharts
    "end": 'shape=box, style="rounded,filled", fillcolor="#D4EDDA", color="#3C9D5D"',
    "dec": 'shape=diamond, style="filled", fillcolor="#FFF4D6", color="#F0A500", margin="0.02"',
    "bad": 'fillcolor="#F8D7DA", color="#C0392B"',
    "act": "",
    "evt": 'fillcolor="#FFF4D6", color="#B07A00"',  # schedules an event
}


def flowchart(title, nodes, edges):
    """nodes: (id, kind, label); edges: (from, to, label)."""
    out = [HEADER % title]
    for nid, kind, label in nodes:
        out.append(f'  {nid} [label="{label}", {STYLE[kind]}];')
    for a, b, label in edges:
        extra = ', constraint=false, style=dashed' if label.startswith("~") else ""
        out.append(f'  {a} -> {b} [label=" {label.lstrip("~")}"{extra}];')
    out.append("}")
    return "\n".join(out)


def render(dot_text, name):
    subprocess.run(["dot", "-Tpng", "-Gdpi=150", "-o", os.path.join(OUT, name)],
                   input=dot_text, text=True, check=True)


MAIN_LOOP = flowchart(
    "הלולאה הראשית של הסימולציה (יום אחד)",
    [
        ("s", "end", "התחלה"),
        ("init", "act", "רוטינת אתחול\nשעון = 0, תורים ריקים, כל העובדים פנויים\nסוכמים ומונים = 0, הוצאה קבועה 4,500"),
        ("cal", "evt", "אתחול היומן\nprivate_arrival\ncrate_arrival (30)\nshipment (60)\nclose (480)"),
        ("pop", "act", "רוטינת תזמון\nשולפים מהיומן את האירוע הקטן ביותר\nלפי (זמן, קבוצה, דרגה, מספר סידורי)"),
        ("clk", "act", "מקדמים את השעון\nעכשיו = זמן האירוע"),
        ("hnd", "act", "רוטינת האירוע לפי הסוג\nמעדכנים מצב וסוכמים\nומתזמנים אירועים עתידיים ביומן"),
        ("isend", "dec", "האם זה\nאירוע close?"),
        ("rep", "act", "מחולל דוחות\nמדדי היום: רווח נטו, מסירות,\nאיחורים, נטישות, ניצולות"),
        ("e", "end", "סיום"),
    ],
    [("s", "init", ""), ("init", "cal", ""), ("cal", "pop", ""), ("pop", "clk", ""),
     ("clk", "hnd", ""), ("hnd", "isend", ""), ("isend", "pop", "~לא"),
     ("isend", "rep", "כן"), ("rep", "e", "")],
)

PRIVATE_ARRIVAL = flowchart(
    "טיפול באירוע private_arrival",
    [
        ("s", "end", "אירוע הגעת לקוח פרטי\nprivate_arrival"),
        ("t", "act", "t = עכשיו"),
        ("x", "act", "דוגמים זמן ביניים x\nמעריכי, לפי תוחלת המקטע של t\n(4 / 3 / 5 דקות)"),
        ("d1", "dec", "t + x לפני\nגבול המקטע?"),
        ("d2", "dec", "הגבול\nהוא 420?"),
        ("nb", "act", "t = הגבול\nעוברים למקטע הבא"),
        ("nx", "evt", "מתזמנים את ההגעה הבאה\nprivate_arrival\nבזמן t + x"),
        ("no", "act", "אין עוד הגעות\nפרטיות היום"),
        ("dev", "act", "מכשיר חדש עם מספר סידורי\nסוג: רמקול 0.5, מקרן 0.25, מצלמה 0.25\nלקוח: דחוף בהסתברות 0.245, אחרת רגיל\nמועד מסירה: 180 דקות מעכשיו (רגיל)\nאו 100 דקות (דחוף)"),
        ("q", "act", "מעדכנים שטח תור הקליטה\nהמכשיר נכנס לסוף התור\nמונה ההגעות עולה ב־1"),
        ("rn", "evt", "מתזמנים פקיעת סבלנות\nintake_renege\nבעוד 20 (רגיל) או 14 (דחוף)"),
        ("ss", "evt", "מתזמנים התחלת שירות בקליטה\nstart_service\nעכשיו"),
        ("e", "end", "חזרה ללולאה"),
    ],
    [("s", "t", ""), ("t", "x", ""), ("x", "d1", ""), ("d1", "nx", "כן"),
     ("d1", "d2", "לא"), ("d2", "no", "כן"), ("d2", "nb", "לא"), ("nb", "x", "~"),
     ("nx", "dev", ""), ("no", "dev", ""), ("dev", "q", ""), ("q", "rn", ""),
     ("rn", "ss", ""), ("ss", "e", "")],
)

REPAIR_END = flowchart(
    "טיפול באירוע repair_end",
    [
        ("s", "end", "אירוע סיום תיקון\nrepair_end"),
        ("pay", "act", "מעדכנים שטח B של הטכנאי\nעלות תיקון: 2 ₪ לכל דקה\nמתחילת התיקון ועד עכשיו"),
        ("cnt", "act", "זמן סיום התיקון של המכשיר = עכשיו\nמונה התיקונים של הטכנאי עולה ב־1"),
        ("room", "dec", "הבודק פנוי, או בתור\nהבדיקה פחות מ־6?"),
        ("blk", "bad", "חסימה: המכשיר נשאר על השולחן\nהטכנאי חסום, זמן תחילת חסימה = עכשיו\nישוחרר באירוע\nstart_service\nשל הבדיקה"),
        ("toq", "act", "מעדכנים שטח תור הבדיקה\nהמכשיר נכנס לסוף התור"),
        ("ssq", "evt", "מתזמנים התחלת בדיקה\nstart_service\nעכשיו"),
        ("brk", "dec", "6 תיקונים מאז ההפסקה,\nוהשעה לפני 480?"),
        ("bk", "evt", "הטכנאי בהפסקה\nמתזמנים break_end\nבעוד 10 דקות"),
        ("fr", "evt", "הטכנאי פנוי, מתזמנים\nstart_service\nלאותו מסלול, עכשיו"),
        ("e", "end", "חזרה ללולאה"),
    ],
    [("s", "pay", ""), ("pay", "cnt", ""), ("cnt", "room", ""), ("room", "toq", "כן"),
     ("room", "blk", "לא"), ("toq", "ssq", ""), ("ssq", "brk", ""), ("brk", "bk", "כן"),
     ("brk", "fr", "לא"), ("bk", "e", ""), ("fr", "e", ""), ("blk", "e", "")],
)

QA_END = flowchart(
    "טיפול באירוע qa_end",
    [
        ("s", "end", "אירוע סיום בדיקת איכות\nqa_end"),
        ("fr", "act", "מעדכנים שטח B, הבודק מתפנה\nמספר הבדיקות של המכשיר עולה ב־1"),
        ("first", "dec", "בדיקה\nראשונה?"),
        ("p1", "act", "p = 0.12 (קצר)\nאו 0.20 (מורכב)"),
        ("p2", "act", "p = 0.05"),
        ("u", "act", "דוגמים U ~ U(0,1)"),
        ("fail", "dec", "U < p?\n(נכשל)"),
        ("first2", "dec", "בדיקה\nראשונה?"),
        ("rep", "act", "תיקון חוזר: מעדכנים שטח\nהמכשיר נכנס לסוף תור אותו מסלול"),
        ("ssr", "evt", "מתזמנים\nstart_service\nלמסלול, עכשיו"),
        ("rec", "bad", "כישלון סופי: מיחזור מיידי\nקנס 60 ₪, מונה הכישלונות עולה ב־1\nבלי שימוש במשאב נוסף"),
        ("pk", "act", "עבר: מעדכנים שטח\nהמכשיר נכנס לסוף תור האריזה"),
        ("ssp", "evt", "מתזמנים\nstart_service\nלאריזה, עכשיו"),
        ("ssq", "evt", "הבודק פנוי, מתזמנים\nstart_service\nלבדיקה, עכשיו"),
        ("e", "end", "חזרה ללולאה"),
    ],
    [("s", "fr", ""), ("fr", "first", ""), ("first", "p1", "כן"), ("first", "p2", "לא"),
     ("p1", "u", ""), ("p2", "u", ""), ("u", "fail", ""), ("fail", "pk", "לא"),
     ("fail", "first2", "כן"), ("first2", "rep", "כן"), ("first2", "rec", "לא"),
     ("rep", "ssr", ""), ("pk", "ssp", ""), ("ssr", "ssq", ""), ("rec", "ssq", ""),
     ("ssp", "ssq", ""), ("ssq", "e", "")],
)

START_SERVICE = flowchart(
    "טיפול באירוע start_service (פרמטר: תחנה)",
    [
        ("s", "end", "אירוע התחלת שירות בתחנה\nstart_service"),
        ("t", "dec", "השעה\nלפני 480?"),
        ("can", "dec", "יש עובד פנוי\nוגם מכשיר בתור?"),
        ("pop", "act", "העובד הפנוי בעל המספר הנמוך\nמעדכנים שטח התור, שולפים את ראש התור\nלסך ההמתנה מוסיפים את זמן\nההמתנה של המכשיר בתור"),
        ("bsy", "act", "מעדכנים שטח B, העובד תפוס\nתיקון ראשון: חלקים 15 ₪ (קצר) או 45 ₪ (מורכב)\nאריזה: 4 ₪\nקליטה: מסמנים שהקליטה התחילה"),
        ("end", "evt", "דוגמים משך שירות לפי התחנה\nמתזמנים את אירוע הסיום שלה\nintake_end ... delivery_end"),
        ("isqa", "dec", "התחנה היא\nבדיקת האיכות?"),
        ("blk", "dec", "יש טכנאי חסום\nוגם מקום בתור?"),
        ("mv", "act", "החסום שסיים תיקון ראשון\n(שוויון: מספר סידורי נמוך)\nהמכשיר נכנס לסוף תור הבדיקה"),
        ("brk", "dec", "6 תיקונים מאז\nההפסקה?"),
        ("bk", "evt", "הטכנאי בהפסקה\nמתזמנים\nbreak_end\nבעוד 10 דקות"),
        ("fr", "evt", "הטכנאי פנוי, מתזמנים\nstart_service\nלמסלול שלו, עכשיו"),
        ("e", "end", "חזרה ללולאה"),
    ],
    [("s", "t", ""), ("t", "e", "לא"), ("t", "can", "כן"), ("can", "e", "לא"),
     ("can", "pop", "כן"), ("pop", "bsy", ""), ("bsy", "end", ""), ("end", "isqa", ""),
     ("isqa", "can", "~לא"), ("isqa", "blk", "כן"), ("blk", "can", "~לא"),
     ("blk", "mv", "כן"), ("mv", "brk", ""), ("brk", "bk", "כן"), ("brk", "fr", "לא"),
     ("bk", "blk", "~"), ("fr", "blk", "~")],
)


def main():
    os.makedirs(OUT, exist_ok=True)
    draw_event_graph()
    for text, name in [(MAIN_LOOP, "main_loop.png"),
                       (PRIVATE_ARRIVAL, "flow_private_arrival.png"),
                       (REPAIR_END, "flow_repair_end.png"),
                       (QA_END, "flow_qa_end.png"),
                       (START_SERVICE, "flow_start_service.png")]:
        render(text, name)
    print("saved to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
