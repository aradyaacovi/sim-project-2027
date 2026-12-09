"""Stage 3 - draw the class diagram: python src/stage3_class_diagram.py
Output: notes/stage3_figures/class_diagram.png"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
boxes = {
 "Config":      (0.02,0.62,["n_intake ... n_delivery","qa_queue_capacity = 6","due_minutes, patience","p_fail_first, p_fail_second","revenue, costs, penalties","package_cost"]),
 "Metrics":     (0.02,0.10,["arrived, reneged_intake","delivered, delivered_late","final_failures, not_finished","revenue, costs, penalties","net_profit()"]),
 "Station":     (0.36,0.62,["name","workers [ ]","queue","free_worker()"]),
 "DeviceQueue": (0.36,0.10,["items [ ], capacity","priority_urgent","area (Q(t)), total_wait","add() pop() remove()","is_full()"]),
 "Worker":      (0.72,0.78,["id, station","busy, device","busy_area (B(t))","start() release()"]),
 "Technician":  (0.72,0.52,["repairs_done (breaks)","blocked, blocked_time","on_break"]),
 "Device":      (0.72,0.10,["serial, source, type","arrival_time, due_time","path, qa_checks","space, customer"]),
 "Customer":    (0.72,-0.17,["id, service","pickup_visit"]),
 "EventCalendar":(0.02,-0.30,["heap of Event","schedule() next_event()"]),
 "Event":       (0.36,-0.30,["time, kind","device, worker, visit","key = (time, group,","  rank, serial, seq)"]),
}
W,LH=0.27,0.042
fig,ax=plt.subplots(figsize=(13,11)); ax.set_xlim(0,1); ax.set_ylim(-0.42,1.08); ax.axis("off")
pos={}
for name,(x,y,lines) in boxes.items():
    h=LH*(len(lines)+1.3)
    ax.add_patch(FancyBboxPatch((x,y),W,h,boxstyle="round,pad=0.005",fc="#eef3fb",ec="#2b4c7e",lw=1.5))
    ax.plot([x,x+W],[y+h-LH*1.2]*2,color="#2b4c7e",lw=1)
    ax.text(x+W/2,y+h-LH*0.6,name,ha="center",va="center",fontsize=13,weight="bold")
    for i,l in enumerate(lines):
        ax.text(x+0.01,y+h-LH*(1.8+i),l,va="center",fontsize=10,family="monospace")
    pos[name]=(x,y,W,h)
def arrow(a,b,label,sa,sb):
    def pt(n,s):
        x,y,w,h=pos[n]; return {"L":(x,y+h/2),"R":(x+w,y+h/2),"T":(x+w/2,y+h),"B":(x+w/2,y)}[s]
    p,q=pt(a,sa),pt(b,sb)
    ax.annotate("",xy=q,xytext=p,arrowprops=dict(arrowstyle="-|>",color="#555",lw=1.3))
    ax.text((p[0]+q[0])/2,(p[1]+q[1])/2+0.025,label,ha="center",fontsize=9,color="#a33",bbox=dict(fc="white",ec="none",pad=1))
arrow("Station","Worker","has 1..n","R","L")
arrow("Station","DeviceQueue","has 1","B","T")
arrow("Technician","Worker","is a","T","B")
arrow("DeviceQueue","Device","holds 0..n","R","L")
arrow("Device","Customer","owner (private)","B","T")
arrow("EventCalendar","Event","holds 0..n","R","L")
arrow("Metrics","Config","reads","T","B")
ax.set_title("Stage 3 - base classes and how they connect",fontsize=15)
plt.savefig("notes/stage3_figures/class_diagram.png",dpi=130,bbox_inches="tight")
