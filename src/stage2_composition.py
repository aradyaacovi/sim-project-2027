"""Stage 2 - the composition method, step by step, with figures.

Run from the project folder:  python src/stage2_composition.py
Nothing here changes the sampler. It shows, for the two variables sampled by
composition (short repair time f_R and QA time f_Q), the recipe from tutorial 4:
  1. split f into pieces            2. weight of each piece = its area
  3. normalize each piece f_j/p_j   4. inverse transform inside each piece
  5. the final algorithm: u1 picks the piece, u2 samples inside it
and checks every step against the code in src/sampler.py.

Figures (notes/stage2_figures/):
  composition_<name>_pieces.png   steps 1, 2 and the selector of step 5
  composition_<name>_inverse.png  steps 3, 4 (normalized pieces and their inverse)
  composition_<name>_check.png    10,000 samples from Sampler vs f, and share of each piece vs p_j
"""
import sys
from fractions import Fraction
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "src")
from sampler import Sampler

FIG_DIR = "notes/stage2_figures"
N = 10_000
SEED = 42                      # same seed as stage2_check.py
COLORS = ["#80CEED", "#F2B45A", "#E0457B"]   # piece 1, 2, 3
U2_EXAMPLE = 0.75             # one u2 shown in every piece of the inverse figure


# ---------- the two densities, written piece by piece from the requirements ----------
# each piece: interval, f on it, weight p (exact), normalized f_j, F_j, inverse x(u), labels
SHORT = dict(
    name="short", title="Short repair time f_R(x)", var="x",
    pieces=[
        dict(a=4, b=8, f=lambda x: (x - 4) ** 2 / 192, p=Fraction(1, 9),
             f_lab=r"$(x-4)^2/192$", fn_lab=r"$f_1=3(x-4)^2/64$",
             F_lab=r"$F_1=((x-4)/4)^3$", inv=lambda u: 4 + 4 * u ** (1 / 3),
             inv_lab=r"$x=4+4u_2^{1/3}$"),
        dict(a=8, b=12, f=lambda x: 1 / 12 + 0 * x, p=Fraction(1, 3),
             f_lab=r"$1/12$", fn_lab=r"$f_2=1/4$ (U(8,12))",
             F_lab=r"$F_2=(x-8)/4$", inv=lambda u: 8 + 4 * u,
             inv_lab=r"$x=8+4u_2$"),
        dict(a=12, b=16, f=lambda x: 5 * (16 - x) / 72, p=Fraction(5, 9),
             f_lab=r"$5(16-x)/72$", fn_lab=r"$f_3=(16-x)/8$",
             F_lab=r"$F_3=1-((16-x)/4)^2$", inv=lambda u: 16 - 4 * np.sqrt(1 - u),
             inv_lab=r"$x=16-4\sqrt{1-u_2}$"),
    ],
    sample=lambda s: s.short_repair_time(), mean=Fraction(311, 27),
    u1_example=0.5)               # hand example: u1 = 0.5 > 4/9 -> piece 3

QA = dict(
    name="qa", title="QA time f_Q(t)", var="t",
    pieces=[
        dict(a=2, b=4, f=lambda t: 3 * (t - 2) ** 2 / 16, p=Fraction(1, 2),
             f_lab=r"$3(t-2)^2/16$", fn_lab=r"$f_1=3(t-2)^2/8$",
             F_lab=r"$F_1=((t-2)/2)^3$", inv=lambda u: 2 + 2 * u ** (1 / 3),
             inv_lab=r"$t=2+2u_2^{1/3}$"),
        dict(a=4, b=6, f=lambda t: 1 / 8 + 0 * t, p=Fraction(1, 4),
             f_lab=r"$1/8$", fn_lab=r"$f_2=1/2$ (U(4,6))",
             F_lab=r"$F_2=(t-4)/2$", inv=lambda u: 4 + 2 * u,
             inv_lab=r"$t=4+2u_2$"),
        dict(a=6, b=10, f=lambda t: (10 - t) / 32, p=Fraction(1, 4),
             f_lab=r"$(10-t)/32$", fn_lab=r"$f_3=(10-t)/8$",
             F_lab=r"$F_3=1-((10-t)/4)^2$", inv=lambda u: 10 - 4 * np.sqrt(1 - u),
             inv_lab=r"$t=10-4\sqrt{1-u_2}$"),
    ],
    sample=lambda s: s.qa_time(), mean=Fraction(29, 6),
    u1_example=0.9)               # hand example: u1 = 0.9 > 3/4 -> piece 3


# ---------- the checks (each step against a value found by hand) ----------
def area(piece):
    """Step 2: the area of a piece, numerically (trapezoids on a fine grid)."""
    g = np.linspace(piece["a"], piece["b"], 20001)
    return np.trapezoid(piece["f"](g), g)


def check_steps(dist):
    pcs = dist["pieces"]
    # step 2: numeric area = weight found by hand, and the weights add up to 1
    for pc in pcs:
        assert abs(area(pc) - float(pc["p"])) < 1e-6, (dist["name"], pc["a"], area(pc))
    assert sum(pc["p"] for pc in pcs) == 1
    # step 4: inverse maps u=0 to the left end and u=1 to the right end, and is F_j^-1
    for pc in pcs:
        assert abs(pc["inv"](0.0) - pc["a"]) < 1e-12 and abs(pc["inv"](1.0) - pc["b"]) < 1e-12
        x = pc["inv"](U2_EXAMPLE)
        g = np.linspace(pc["a"], x, 20001)   # F_j(x) = area of f_j from a to x
        assert abs(np.trapezoid(pc["f"](g), g) / float(pc["p"]) - U2_EXAMPLE) < 1e-6
    return [float(pc["p"]) for pc in pcs]


class ScriptedSampler(Sampler):
    """Sampler that returns given u values in order, to run the code on a hand example."""
    def __init__(self, us):
        self.us = list(us)

    def uniform01(self):
        return self.us.pop(0)


def hand_examples():
    """Step 5 by hand, run through the real methods of Sampler."""
    # short repair: u1 = 0.5 > 4/9 -> piece 3, x = 16 - 4*sqrt(0.25) = 14
    assert abs(ScriptedSampler([0.5, 0.75]).short_repair_time() - 14.0) < 1e-12
    # short repair: u1 = 0.05 <= 1/9 -> piece 1, x = 4 + 4*0.125^(1/3) = 6
    assert abs(ScriptedSampler([0.05, 0.125]).short_repair_time() - 6.0) < 1e-12
    # short repair: u1 = 0.3 in (1/9, 4/9] -> piece 2, x = 8 + 4*0.75 = 11
    assert abs(ScriptedSampler([0.3, 0.75]).short_repair_time() - 11.0) < 1e-12
    # QA: u1 = 0.5 <= 1/2 -> piece 1, t = 2 + 2*0.75^(1/3) = 3.817
    assert abs(ScriptedSampler([0.5, 0.75]).qa_time() - (2 + 2 * 0.75 ** (1 / 3))) < 1e-12
    # QA: u1 = 0.9 > 3/4 -> piece 3, t = 10 - 4*sqrt(0.25) = 8
    assert abs(ScriptedSampler([0.9, 0.75]).qa_time() - 8.0) < 1e-12


def draw(dist):
    """N samples from the real Sampler. The pieces are disjoint intervals,
    so the piece of each sample is known from its value."""
    np.random.seed(SEED)
    s = Sampler()
    x = np.array([dist["sample"](s) for _ in range(N)])
    edges = [pc["b"] for pc in dist["pieces"][:-1]]
    piece = np.digitize(x, edges)            # 0, 1, 2
    return x, piece


# ---------- figures ----------
def plot_pieces(dist):
    """Step 1 (the pieces), step 2 (weight = area) and the selector of step 5."""
    pcs, v = dist["pieces"], dist["var"]
    fig, ax = plt.subplots(1, 2, figsize=(15, 4.8), gridspec_kw=dict(width_ratios=[1.5, 1]))
    top = max(pc["f"](np.linspace(pc["a"], pc["b"], 200)).max() for pc in pcs)
    for j, (pc, c) in enumerate(zip(pcs, COLORS), start=1):
        g = np.linspace(pc["a"], pc["b"], 300)
        y = pc["f"](g)
        ax[0].fill_between(g, y, color=c, alpha=0.75, edgecolor="black",
                           label=f"piece {j}: {pc['f_lab']} on [{pc['a']},{pc['b']}]")
        # the weight is written just above its own piece
        ax[0].text((pc["a"] + pc["b"]) / 2, (y.max() + y.mean()) / 2 + 0.06 * top,
                   f"$p_{j}$ = area = {pc['p']}", ha="center", fontsize=12, weight="bold")
    ax[0].set_ylim(0, top * 1.3)
    ax[0].set_xlabel(f"{v} [minutes]"); ax[0].set_ylabel("density")
    ax[0].set_title(f"Steps 1-2: {dist['title']} split into 3 pieces, weight = area")
    ax[0].legend(loc="upper left", fontsize=9)
    # the selector: [0,1] cut by the cumulative weights
    cum = np.cumsum([0] + [float(pc["p"]) for pc in pcs])
    for j, c in enumerate(COLORS):
        ax[1].barh(0, cum[j + 1] - cum[j], left=cum[j], height=0.5, color=c,
                   edgecolor="black")
        ax[1].text((cum[j] + cum[j + 1]) / 2, 0, f"piece {j + 1}", ha="center",
                   va="center", fontsize=11)
    for k, cut in enumerate(cum):
        lab = str(sum((pc["p"] for pc in pcs[:k]), Fraction(0)))
        ax[1].text(cut, -0.36, lab, ha="center", va="top", fontsize=11)
    u1 = dist["u1_example"]
    ax[1].annotate(f"example $u_1$ = {u1}", xy=(u1, 0.25), xytext=(u1, 0.75), ha="center", fontsize=11,
                   arrowprops=dict(arrowstyle="->", lw=2))
    ax[1].set_xlim(-0.03, 1.03); ax[1].set_ylim(-0.7, 1.0)
    ax[1].set_yticks([]); ax[1].set_xlabel("$u_1$")
    ax[1].set_title("Step 5: $u_1$ chooses the piece (cumulative weights)")
    plt.tight_layout()
    plt.savefig(f"{FIG_DIR}/composition_{dist['name']}_pieces.png", dpi=130); plt.close()


def plot_inverse(dist):
    """Step 3 (normalized pieces, area 1 each) and step 4 (F_j and its inverse)."""
    pcs, v = dist["pieces"], dist["var"]
    fig, ax = plt.subplots(2, 3, figsize=(15, 7.5))
    for j, (pc, c) in enumerate(zip(pcs, COLORS)):
        g = np.linspace(pc["a"], pc["b"], 300)
        fn = pc["f"](g) / float(pc["p"])
        ax[0, j].fill_between(g, fn, color=c, alpha=0.75, edgecolor="black")
        ax[0, j].set_ylim(0, fn.max() * 1.35)
        ax[0, j].set_title(f"Step 3, piece {j + 1}: {pc['fn_lab']}\n"
                           f"= ({pc['f_lab']}) / {pc['p']},  area = 1", fontsize=10)
        ax[0, j].set_xlabel(f"{v}")
        # F_j and the inverse for one u2
        F = np.array([np.trapezoid(pc["f"](np.linspace(pc["a"], t, 400)),
                                   np.linspace(pc["a"], t, 400)) for t in g]) / float(pc["p"])
        x0 = pc["inv"](U2_EXAMPLE)
        ax[1, j].plot(g, F, color="black", lw=2, label=pc["F_lab"])
        ax[1, j].hlines(U2_EXAMPLE, pc["a"], x0, color=c, lw=2.5)
        ax[1, j].annotate("", xy=(x0, 0), xytext=(x0, U2_EXAMPLE),
                          arrowprops=dict(arrowstyle="->", lw=2.5, color=c))
        ax[1, j].text(pc["a"] + 0.05 * (pc["b"] - pc["a"]), U2_EXAMPLE + 0.04,
                      f"$u_2$ = {U2_EXAMPLE}", fontsize=10)
        ax[1, j].text(x0, 0.04, f" {v} = {x0:.3f}", fontsize=10)
        ax[1, j].set_ylim(0, 1.05)
        ax[1, j].set_title(f"Step 4: {pc['inv_lab']}", fontsize=11)
        ax[1, j].set_xlabel(f"{v}"); ax[1, j].legend(loc="upper left", fontsize=9)
    ax[0, 0].set_ylabel("normalized density $f_j$")
    ax[1, 0].set_ylabel("$F_j$")
    fig.suptitle(f"{dist['title']}: normalize each piece, then inverse transform inside it",
                 fontsize=13)
    plt.tight_layout()
    plt.savefig(f"{FIG_DIR}/composition_{dist['name']}_inverse.png", dpi=130); plt.close()


def plot_check(dist, x, piece):
    """Check: histogram of N samples from the code, colored by piece, vs f;
    and the share of samples in each piece vs the weight p_j."""
    pcs, v = dist["pieces"], dist["var"]
    fig, ax = plt.subplots(1, 2, figsize=(15, 4.8), gridspec_kw=dict(width_ratios=[1.5, 1]))
    bins = np.arange(pcs[0]["a"], pcs[-1]["b"] + 1e-9, 0.25)   # piece limits fall on bin edges
    ax[0].hist([x[piece == j] for j in range(3)], bins=bins, stacked=True, density=False,
               weights=[np.full((piece == j).sum(), 1 / (N * (bins[1] - bins[0]))) for j in range(3)],
               color=COLORS, edgecolor="black", alpha=0.8,
               label=[f"samples from piece {j + 1}" for j in range(3)])
    for pc in pcs:
        g = np.linspace(pc["a"], pc["b"], 300)
        ax[0].plot(g, pc["f"](g), color="black", lw=2)
    ax[0].plot([], [], color="black", lw=2, label="theoretical density")
    ax[0].set_xlabel(f"{v} [minutes]"); ax[0].set_ylabel("density")
    ax[0].set_title(f"Check: {N:,} samples from Sampler (seed {SEED}), "
                    f"mean {x.mean():.3f} vs {float(dist['mean']):.3f} by hand")
    ax[0].legend(loc="upper left", fontsize=9)
    share = np.array([(piece == j).mean() for j in range(3)])
    p = np.array([float(pc["p"]) for pc in pcs])
    pos = np.arange(1, 4); w = 0.38
    b1 = ax[1].bar(pos - w / 2, share, w, color=COLORS, edgecolor="black",
                   label="share of samples")
    b2 = ax[1].bar(pos + w / 2, p, w, color="white", edgecolor="black", hatch="//",
                   label="weight $p_j$")
    ax[1].bar_label(b1, labels=[f"{s:.3f}" for s in share], fontsize=10)
    ax[1].bar_label(b2, labels=[f"{pc['p']}={float(pc['p']):.3f}" for pc in pcs], fontsize=10)
    ax[1].set_xticks(pos, [f"piece {j}" for j in pos])
    ax[1].set_ylim(0, p.max() * 1.3); ax[1].set_ylabel("share")
    ax[1].set_title("How often $u_1$ chose each piece")
    ax[1].legend(loc="upper left", fontsize=9)
    plt.tight_layout()
    plt.savefig(f"{FIG_DIR}/composition_{dist['name']}_check.png", dpi=130); plt.close()
    return share


def main():
    hand_examples()
    out = {}
    for dist in (SHORT, QA):
        p = check_steps(dist)
        x, piece = draw(dist)
        plot_pieces(dist); plot_inverse(dist)
        share = plot_check(dist, x, piece)
        out[dist["name"]] = dict(weights=p, share=share.tolist(), mean=float(x.mean()),
                                 mean_hand=float(dist["mean"]))
        print(f"{dist['title']}: weights {[str(pc['p']) for pc in dist['pieces']]}, "
              f"share {np.round(share, 4).tolist()}, mean {x.mean():.4f} "
              f"vs {float(dist['mean']):.4f} by hand")
    print("all composition checks passed")
    return out


if __name__ == "__main__":
    main()
