"""Stage 2, composition sampling for the short repair time f_R and the QA time f_Q.

Each density is split into three pieces. u1 picks the piece by its weight p_j (the area),
u2 is the inverse transform inside the piece. Same code as in the Colab notebook.
Run: python src/stage2_composition.py   (saves the figures to notes/stage2_figures/)
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

colors = ["#8fd3f4", "#f7c27a", "#e0568a"]
OUT = os.path.join(os.path.dirname(__file__), "..", "notes", "stage2_figures")

# ---- short repair time, x in [4, 16] ----
a_R = [4, 8, 12, 16]
p_R = [1/9, 1/3, 5/9]

def fR1(x): return (x - 4)**2 / 192
def fR2(x): return np.full(len(x), 1/12)
def fR3(x): return 5 * (16 - x) / 72
def FR1(x): return (x - 4)**3 / 64
def FR2(x): return (x - 8) / 4
def FR3(x): return 1 - (16 - x)**2 / 16
def invR1(u): return 4 + 4 * u**(1/3)
def invR2(u): return 8 + 4 * u
def invR3(u): return 16 - 4 * np.sqrt(1 - u)

def sample_R():
    u1 = np.random.random()
    u2 = np.random.random()
    if u1 < 1/9:
        return invR1(u2), 0
    elif u1 < 4/9:
        return invR2(u2), 1
    else:
        return invR3(u2), 2

# ---- QA time, t in [2, 10] ----
a_Q = [2, 4, 6, 10]
p_Q = [1/2, 1/4, 1/4]

def fQ1(t): return 3 * (t - 2)**2 / 16
def fQ2(t): return np.full(len(t), 1/8)
def fQ3(t): return (10 - t) / 32
def FQ1(t): return (t - 2)**3 / 8
def FQ2(t): return (t - 4) / 2
def FQ3(t): return 1 - (10 - t)**2 / 16
def invQ1(u): return 2 + 2 * u**(1/3)
def invQ2(u): return 4 + 2 * u
def invQ3(u): return 10 - 4 * np.sqrt(1 - u)

def sample_Q():
    u1 = np.random.random()
    u2 = np.random.random()
    if u1 < 1/2:
        return invQ1(u2), 0
    elif u1 < 3/4:
        return invQ2(u2), 1
    else:
        return invQ3(u2), 2


def plot_pieces(f, a, p, title, name):
    # the area under each piece is its weight p_j
    plt.figure(figsize=(7, 4))
    for j in range(3):
        g = np.linspace(a[j], a[j + 1], 200)
        y = f[j](g)
        plt.fill_between(g, y, color=colors[j], edgecolor="black", label="piece " + str(j + 1))
        plt.text((a[j] + a[j + 1]) / 2, y.mean() + 0.01, "p" + str(j + 1) + " = " + str(round(p[j], 3)),
                 ha="center", fontweight="bold")
    plt.xlabel("minutes")
    plt.ylabel("density")
    plt.title(title)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, name))
    plt.close()


def plot_inverse(F, inv, a, u2, title, name):
    # F_j(x) = u2 gives the sample inside piece j
    plt.figure(figsize=(10, 3.6))
    for j in range(3):
        g = np.linspace(a[j], a[j + 1], 200)
        x = inv[j](u2)
        plt.subplot(1, 3, j + 1)
        plt.plot(g, F[j](g), color="black")
        plt.hlines(u2, a[j], x, color=colors[j], linewidth=2)
        plt.vlines(x, 0, u2, color=colors[j], linewidth=2)
        plt.title("piece " + str(j + 1) + ": x = " + str(round(x, 2)) + " for u2 = " + str(u2))
        plt.xlabel("minutes")
        if j == 0:
            plt.ylabel("F_j")
    plt.suptitle(title)
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, name))
    plt.close()


def plot_check(f, a, p, sample, n, title, name):
    # draw n samples, compare their histogram and piece shares with the theory
    x = []
    piece = []
    for i in range(n):
        xi, j = sample()
        x.append(xi)
        piece.append(j)
    x = np.array(x)
    piece = np.array(piece)
    bins = np.linspace(a[0], a[3], 31)
    plt.figure(figsize=(10, 4))
    plt.subplot(1, 2, 1)
    for j in range(3):
        plt.hist(x[piece == j], bins=bins, weights=np.ones(sum(piece == j)) / n / (bins[1] - bins[0]),
                 color=colors[j], edgecolor="black", label="piece " + str(j + 1))
        g = np.linspace(a[j], a[j + 1], 200)
        plt.plot(g, f[j](g), color="black")
    plt.xlabel("minutes")
    plt.ylabel("density")
    plt.title(title + ": " + str(n) + " samples")
    plt.legend()
    plt.subplot(1, 2, 2)
    share = [sum(piece == j) / n for j in range(3)]
    plt.bar(np.arange(3) - 0.2, share, 0.4, color=colors, edgecolor="black", label="samples")
    plt.bar(np.arange(3) + 0.2, p, 0.4, color="white", edgecolor="black", hatch="//", label="weights p_j")
    plt.xticks(range(3), ["piece 1", "piece 2", "piece 3"])
    plt.title("share of each piece")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUT, name))
    plt.close()
    print(title, "sample mean:", round(x.mean(), 3), "piece shares:", share)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    fR, FR, invR = [fR1, fR2, fR3], [FR1, FR2, FR3], [invR1, invR2, invR3]
    fQ, FQ, invQ = [fQ1, fQ2, fQ3], [FQ1, FQ2, FQ3], [invQ1, invQ2, invQ3]
    # the weights are the areas, and each F_j goes from 0 to 1 over its piece
    for f, F, a, p in [(fR, FR, a_R, p_R), (fQ, FQ, a_Q, p_Q)]:
        for j in range(3):
            g = np.linspace(a[j], a[j + 1], 20001)
            area = np.sum(f[j](g)[:-1]) * (g[1] - g[0])
            assert abs(area - p[j]) < 1e-3
            assert abs(F[j](g[0])) < 1e-12 and abs(F[j](g[-1]) - 1) < 1e-12
    # hand value: u2 = 0.5 in piece 1 of f_R gives 4 + 4 * 0.5 ** (1/3) = 7.17
    assert abs(invR1(0.5) - 7.1748) < 1e-3
    plot_pieces(fR, a_R, p_R, "Short repair time", "composition_short_pieces.png")
    plot_inverse(FR, invR, a_R, 0.5, "Short repair time", "composition_short_inverse.png")
    np.random.seed(42)
    plot_check(fR, a_R, p_R, sample_R, 10000, "Short repair time", "composition_short_check.png")
    plot_pieces(fQ, a_Q, p_Q, "QA time", "composition_qa_pieces.png")
    plot_inverse(FQ, invQ, a_Q, 0.5, "QA time", "composition_qa_inverse.png")
    np.random.seed(42)
    plot_check(fQ, a_Q, p_Q, sample_Q, 10000, "QA time", "composition_qa_check.png")
