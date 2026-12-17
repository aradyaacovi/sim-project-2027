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
    process_flow.png         - path of one device through the lab (top of the notebook)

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
    ("private_arrival", "first arrival"),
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
    ("start_service", "break_end", "unblocked technician,\n6 repairs: 10 min"),
    ("repair_end", "break_end", "not blocked,\n6 repairs: 10 min"),
    ("packing_end", "pickup_arrival", "private: U(10,25)"),
    ("pickup_arrival", "pickup_renege", "15 min"),
    ("pickup_renege", "pickup_arrival", "still waiting\n(same visit): 30 min"),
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
    ("start_service", "start_service", "unblocked\ntechnician free"),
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
        ' fontname="DejaVu Sans", label="Event Graph: Fix Before the Fest (group 29)",'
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
        '    la1 [label=""]; lb1 [label="scheduled after a delay"];',
        '    la2 [label=""]; lb2 [label="scheduled now (zero delay)"];',
        '    init_leg [shape=point, width=0.01, style=invis]; lb3 [label="initial event (calendar at t = 0)"];',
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
  graph [rankdir=TB, nodesep=0.4, ranksep=0.35, fontname="DejaVu Sans", bgcolor="white",
         pad=0.3, labelloc=t, fontsize=18, label="%s", splines=true];
  node  [fontname="DejaVu Sans", fontsize=13, shape=box, style="rounded,filled",
         fillcolor="#E8F1FB", color="#4A90D9", penwidth=1.4, margin="0.18,0.08"];
  edge  [fontname="DejaVu Sans", fontsize=12, color="#555555", arrowsize=0.7];
"""
STYLE = {  # node kinds, the same in all flowcharts
    "end": 'shape=box, style="rounded,filled", fillcolor="#D4EDDA", color="#3C9D5D"',
    "dec": 'shape=diamond, style="filled", fillcolor="#FFF4D6", color="#F0A500", margin="0.02"',
    "bad": 'fillcolor="#F8D7DA", color="#C0392B"',
    "act": "",
    "evt": 'fillcolor="#FFF4D6", color="#B07A00"',  # schedules an event
    "res": 'fillcolor="#FFFFFF", color="#888888"',  # a state, not an action
}


def flowchart(title, nodes, edges):
    """nodes: (id, kind, label); edges: (from, to, label).
    A label that starts with '~' is a loop back to a box higher up."""
    out = [HEADER % title]
    for nid, kind, label in nodes:
        out.append(f'  {nid} [label="{label}", {STYLE[kind]}];')
    for a, b, label in edges:
        if label.startswith("~"):
            # loop back up: written downwards with dir=back, so the layout stays top-down
            out.append(f'  {b} -> {a} [label=" {label[1:]}", dir=back];')
        else:
            out.append(f'  {a} -> {b} [label=" {label}"];')
    out.append("}")
    return "\n".join(out)


def render(dot_text, name):
    subprocess.run(["dot", "-Tpng", "-Gdpi=150", "-o", os.path.join(OUT, name)],
                   input=dot_text, text=True, check=True)


BACK = "חזרה ללולאה הראשית"

MAIN_LOOP = flowchart(
    "הלולאה הראשית של הסימולציה (יום אחד)",
    [
        ("s", "end", "התחלה"),
        ("init", "act", "רוטינת אתחול\nשעון = 0, תורים ריקים, עובדים פנויים\nסוכמים ומונים = 0, הוצאה קבועה 4,500 ₪"),
        ("cal", "evt", "אירועים ראשונים ביומן\nprivate_arrival\ncrate_arrival (30)\nshipment (60)\nclose (480)"),
        ("pop", "act", "רוטינת תזמון\nשליפת האירוע הקרוב ביומן\nלפי זמן, קבוצה, דרגה ומספר סידורי"),
        ("clk", "act", "קידום השעון\nעכשיו = זמן האירוע"),
        ("hnd", "act", "רוטינת האירוע לפי סוגו\nעדכון מצב וסוכמים\nתזמון אירועים עתידיים"),
        ("isend", "dec", "האירוע הוא\nclose?"),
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
        ("s", "end", "הגעת לקוח פרטי\nprivate_arrival"),
        ("t", "act", "t = עכשיו"),
        ("x", "act", "דגימת זמן בין־הגעות x\nמעריכי, לפי התוחלת במקטע של t\n(4 / 3 / 5 דקות)"),
        ("d1", "dec", "t + x\nלפני סוף המקטע?"),
        ("d2", "dec", "סוף המקטע\nהוא 420?"),
        ("nb", "act", "t = סוף המקטע\nמעבר למקטע הבא"),
        ("nx", "evt", "תזמון ההגעה הבאה\nprivate_arrival\nבזמן t + x"),
        ("no", "act", "אין עוד הגעות\nפרטיות היום"),
        ("dev", "act", "יצירת מכשיר עם מספר סידורי\nסוג: רמקול 0.5, מקרן 0.25, מצלמה 0.25\nשירות: דחוף 0.245, אחרת רגיל\nמועד יעד: 180 דקות (רגיל), 100 (דחוף)"),
        ("q", "act", "עדכון שטח תור הקליטה\nהמכשיר לסוף התור\nמונה ההגעות + 1"),
        ("rn", "evt", "תזמון פקיעת סבלנות\nintake_renege\nבעוד 20 (רגיל) או 14 (דחוף)"),
        ("ss", "evt", "תזמון התחלת שירות בקליטה\nstart_service\nעכשיו"),
        ("e", "end", BACK),
    ],
    [("s", "t", ""), ("t", "x", ""), ("x", "d1", ""), ("d1", "nx", "כן"),
     ("d1", "d2", "לא"), ("d2", "no", "כן"), ("d2", "nb", "לא"), ("nb", "x", "~"),
     ("nx", "dev", ""), ("no", "dev", ""), ("dev", "q", ""), ("q", "rn", ""),
     ("rn", "ss", ""), ("ss", "e", "")],
)

REPAIR_END = flowchart(
    "טיפול באירוע repair_end",
    [
        ("s", "end", "סיום תיקון\nrepair_end"),
        ("pay", "act", "עדכון שטח B של הטכנאי\nעלות תיקון: 2 ₪ לדקה\nמתחילת התיקון ועד עכשיו"),
        ("cnt", "act", "זמן סיום התיקון של המכשיר = עכשיו\nמונה התיקונים של הטכנאי + 1"),
        ("room", "dec", "הבודק פנוי, או בתור\nהבדיקה פחות מ־6?"),
        ("blk", "bad", "חסימה\nהמכשיר נשאר על השולחן\nהטכנאי חסום מעכשיו\nישוחרר ב־\nstart_service\nשל הבדיקה"),
        ("toq", "act", "עדכון שטח תור הבדיקה\nהמכשיר לסוף התור"),
        ("ssq", "evt", "תזמון התחלת בדיקה\nstart_service\nעכשיו"),
        ("brk", "dec", "6 תיקונים מאז ההפסקה,\nוהשעה לפני 480?"),
        ("bk", "evt", "הטכנאי יוצא להפסקה\nתזמון\nbreak_end\nבעוד 10 דקות"),
        ("fr", "evt", "הטכנאי פנוי\nתזמון\nstart_service\nבאותו מסלול, עכשיו"),
        ("e", "end", BACK),
    ],
    [("s", "pay", ""), ("pay", "cnt", ""), ("cnt", "room", ""), ("room", "toq", "כן"),
     ("room", "blk", "לא"), ("toq", "ssq", ""), ("ssq", "brk", ""), ("brk", "bk", "כן"),
     ("brk", "fr", "לא"), ("bk", "e", ""), ("fr", "e", ""), ("blk", "e", "")],
)

QA_END = flowchart(
    "טיפול באירוע qa_end",
    [
        ("s", "end", "סיום בדיקת איכות\nqa_end"),
        ("fr", "act", "עדכון שטח B, הבודק מתפנה\nמספר הבדיקות של המכשיר + 1"),
        ("first", "dec", "בדיקה\nראשונה?"),
        ("p1", "act", "p = 0.12 (קצר)\np = 0.20 (מורכב)"),
        ("p2", "act", "p = 0.05"),
        ("u", "act", "דגימת U ~ U(0,1)"),
        ("fail", "dec", "U < p?\n(כישלון)"),
        ("first2", "dec", "בדיקה\nראשונה?"),
        ("rep", "act", "תיקון חוזר\nעדכון שטח התור\nהמכשיר לסוף התור של אותו מסלול"),
        ("ssr", "evt", "תזמון\nstart_service\nבמסלול, עכשיו"),
        ("rec", "bad", "כישלון סופי: מיחזור מיידי\nקנס 60 ₪, מונה הכישלונות + 1\nללא שימוש במשאב"),
        ("pk", "act", "עבר את הבדיקה\nעדכון שטח התור\nהמכשיר לסוף תור האריזה"),
        ("ssp", "evt", "תזמון\nstart_service\nבאריזה, עכשיו"),
        ("ssq", "evt", "הבודק פנוי\nתזמון\nstart_service\nבבדיקה, עכשיו"),
        ("e", "end", BACK),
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
        ("s", "end", "התחלת שירות בתחנה\nstart_service"),
        ("t", "dec", "השעה\nלפני 480?"),
        ("can", "dec", "יש עובד פנוי\nוגם מכשיר בתור?"),
        ("pop", "act", "העובד הפנוי עם המספר הנמוך\nעדכון שטח התור, שליפת ראש התור\nזמן ההמתנה של המכשיר\nנוסף לסך ההמתנה"),
        ("bsy", "act", "עדכון שטח B, העובד תפוס\nתיקון ראשון: חלקים 15 ₪ (קצר) או 45 ₪ (מורכב)\nאריזה: 4 ₪\nקליטה: סימון שהקליטה התחילה\nמסירה: מעכשיו הלקוח כבר לא עוזב"),
        ("end", "evt", "דגימת משך השירות בתחנה\nתזמון אירוע הסיום שלה\nintake_end ... delivery_end"),
        ("isqa", "dec", "התחנה היא\nבדיקת האיכות?"),
        ("blk", "dec", "יש טכנאי חסום\nוגם מקום בתור?"),
        ("mv", "act", "הטכנאי החסום שסיים תיקון ראשון\n(בשוויון: מספר סידורי נמוך)\nהמכשיר לסוף תור הבדיקה"),
        ("brk", "dec", "6 תיקונים\nמאז ההפסקה?"),
        ("bk", "evt", "הטכנאי יוצא להפסקה\nתזמון\nbreak_end\nבעוד 10 דקות"),
        ("fr", "evt", "הטכנאי פנוי\nתזמון\nstart_service\nבמסלול שלו, עכשיו"),
        ("e", "end", BACK),
    ],
    [("s", "t", ""), ("t", "e", "לא"), ("t", "can", "כן"), ("can", "e", "לא"),
     ("can", "pop", "כן"), ("pop", "bsy", ""), ("bsy", "end", ""), ("end", "isqa", ""),
     ("isqa:w", "can:w", "~לא"), ("isqa", "blk", "כן"), ("blk:e", "can:e", "~לא"),
     ("blk", "mv", "כן"), ("mv", "brk", ""), ("brk", "bk", "כן"), ("brk", "fr", "לא"),
     ("bk:w", "blk:w", "~"), ("fr:e", "blk:e", "~")],
)

# Process flowchart of one device (top of the notebook). It shows the path of a device,
# not the event logic. Same boxes and arrows as the version drawn in the notebook.
PROCESS = flowchart(
    "המסלול של מכשיר במעבדה",
    [
        ("arr", "end", "הגעת מכשיר\nלקוח פרטי (רגיל / דחוף) או ארגז מחנות"),
        ("qin", "res", "תור קליטה"),
        ("priv", "dec", "לקוח\nפרטי?"),
        ("ren", "dec", "הקליטה התחילה\nלפני פקיעת הסבלנות?"),
        ("left", "bad", "נטישה בקליטה"),
        ("in", "act", "קליטה\n2 פקידים"),
        ("dg", "act", "אבחון\n2 מאבחנים"),
        ("path", "dec", "מסלול\nתיקון?"),
        ("sh", "act", "תיקון קצר\n2 טכנאים"),
        ("cx", "act", "תיקון מורכב\n2 טכנאים"),
        ("room", "dec", "יש מקום\nבבדיקת האיכות?"),
        ("blk", "res", "חסימה: המכשיר נשאר\nעל שולחן הטכנאי"),
        ("qa", "act", "בדיקת איכות\nבודק אחד, עד 6 ממתינים"),
        ("ok", "dec", "עבר את\nהבדיקה?"),
        ("f1", "dec", "כישלון\nראשון?"),
        ("rr", "res", "חזרה לסוף התור של אותו מסלול\n(התיקון החוזר: 60% מהזמן)"),
        ("rec", "bad", "מיחזור\n(כישלון סופי)"),
        ("pk", "act", "אריזה\nעובד אחד"),
        ("src", "dec", "מקור\nהמכשיר?"),
        ("msg", "act", "הודעה ללקוח\nהלקוח מגיע לאיסוף"),
        ("wait", "act", "המתנה למשלוח"),
        ("p15", "dec", "השירות התחיל\nתוך 15 דקות?"),
        ("back", "res", "הלקוח עוזב\nוחוזר אחרי 30 דקות"),
        ("dl", "end", "מסירה ללקוח\nפקיד מסירה אחד"),
        ("truck", "dec", "יש מקום\nברכב היוצא?"),
        ("next", "res", "ממתין ליציאה הבאה"),
        ("ship", "end", "משלוח לחנות"),
    ],
    [("arr", "qin", ""), ("qin", "priv", ""), ("priv", "ren", "כן"), ("priv", "in", "לא (חנות)"),
     ("ren", "left", "לא"), ("ren", "in", "כן"), ("in", "dg", ""), ("dg", "path", ""),
     ("path", "sh", "קצר"), ("path", "cx", "מורכב"), ("sh", "room", ""), ("cx", "room", ""),
     ("room", "blk", "לא"), ("blk", "room", "~כשמתפנה מקום"), ("room", "qa", "כן"),
     ("qa", "ok", ""), ("ok", "pk", "כן"), ("ok", "f1", "לא"), ("f1", "rec", "לא"),
     ("f1", "rr", "כן"), ("rr", "sh", "~קצר"), ("rr", "cx", "~מורכב"), ("pk", "src", ""), ("src", "msg", "פרטי"),
     ("src", "wait", "חנות"), ("msg", "p15", ""), ("p15", "dl", "כן"), ("p15", "back", "לא"),
     ("back", "p15", "~"), ("wait", "truck", ""), ("truck", "ship", "כן"), ("truck", "next", "לא"),
     ("next", "truck", "~")],
)


def main():
    os.makedirs(OUT, exist_ok=True)
    draw_event_graph()
    for text, name in [(MAIN_LOOP, "main_loop.png"),
                       (PRIVATE_ARRIVAL, "flow_private_arrival.png"),
                       (REPAIR_END, "flow_repair_end.png"),
                       (QA_END, "flow_qa_end.png"),
                       (START_SERVICE, "flow_start_service.png"),
                       (PROCESS, "process_flow.png")]:
        render(text, name)
    print("saved to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
