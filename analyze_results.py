import os
import glob
import warnings
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

warnings.filterwarnings("ignore", category=UserWarning)

# ==============================================================================
# 1. CONFIGURAÇÃO E ESTILO VISUAL (PADRÃO PUBLICAÇÃO DUPLA COLUNA ~7.2 INCHES)
# ==============================================================================
DATA_DIR = "Dados"
OUT_DIR = "analysis_output"
FIG_DIR = os.path.join(OUT_DIR, "figures")
TAB_DIR = os.path.join(OUT_DIR, "tables")

os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(TAB_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 8.5,
    "axes.titlesize": 9.0,
    "axes.labelsize": 8.5,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--"
})

PALETTE = {
    "Sequential": "#6e7781",
    "MasterWorker": "#1f77b4",
    "ForkJoin": "#d95f02",
    "Java": "#1f77b4",
    "CSharp": "#d95f02"
}

SCENARIO_ORDER = [
    "C01_Basic4_Early", "C02_Basic4_Late", "C03_Medium4_Mid",
    "C04_Medium4_Late", "C05_Complex4_Mid", "C06_Basic5_Mid",
    "C07_Basic5_Late", "C08_Medium5_Mid", "C09_Complex5_All",
    "C10_Basic6_Long", "C11_Basic7_Long"
]


# ==============================================================================
# 2. FUNÇÕES ESTATÍSTICAS AUXILIARES (EFFECT SIZE & CORREÇÃO POR FAMÍLIA)
# ==============================================================================
def cliffs_delta(x, y):
    """Calcula Cliff's delta não-paramétrico e magnitude (Romano et al., 2006)."""
    x = np.asarray(x)
    y = np.asarray(y)
    nx, ny = len(x), len(y)
    diff = x[:, None] - y[None, :]
    delta = (np.sum(diff > 0) - np.sum(diff < 0)) / (nx * ny)
    abs_d = abs(delta)
    if abs_d < 0.147:
        mag = "negligible"
    elif abs_d < 0.33:
        mag = "small"
    elif abs_d < 0.474:
        mag = "medium"
    else:
        mag = "large"
    return float(delta), mag


def rank_biserial_wilcoxon(x, y):
    """Calcula a Rank-Biserial Correlation (r) para amostras emparelhadas (x - y)."""
    diff = np.asarray(x) - np.asarray(y)
    diff = diff[diff != 0]
    n = len(diff)
    if n == 0:
        return 0.0, "negligible"
    ranks = stats.rankdata(np.abs(diff))
    w_plus = np.sum(ranks[diff > 0])
    w_minus = np.sum(ranks[diff < 0])
    total_rank_sum = n * (n + 1) / 2.0
    r = (w_plus - w_minus) / total_rank_sum
    abs_r = abs(r)
    if abs_r < 0.1:
        mag = "negligible"
    elif abs_r < 0.3:
        mag = "small"
    elif abs_r < 0.5:
        mag = "medium"
    else:
        mag = "large"
    return float(r), mag


def holm_bonferroni(p_values):
    """Aplica correção sequencial de Holm-Bonferroni a um vetor de p-values."""
    p_arr = np.asarray(p_values, dtype=float)
    m = len(p_arr)
    order = np.argsort(p_arr)
    adjusted = np.empty(m, dtype=float)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p_arr[idx]
        val = max(val, prev)
        adjusted[idx] = min(val, 1.0)
        prev = adjusted[idx]
    return adjusted


# ==============================================================================
# 3. CARREGAMENTO E AUDITORIA DOS DADOS
# ==============================================================================
def load_all_data():
    raw_files = sorted(glob.glob(os.path.join(DATA_DIR, "results_*.csv")))
    sum_files = sorted(glob.glob(os.path.join(DATA_DIR, "summary_*.csv")))

    if len(raw_files) != 4 or len(sum_files) != 4:
        raise FileNotFoundError(
            f"Esperados 4 results_*.csv e 4 summary_*.csv em '{DATA_DIR}'. "
            f"Encontrados: {len(raw_files)} raw, {len(sum_files)} summary."
        )

    raw_df = pd.concat([pd.read_csv(f) for f in raw_files], ignore_index=True)
    sum_df = pd.concat([pd.read_csv(f) for f in sum_files], ignore_index=True)

    if "Time_ms" not in raw_df.columns and "Time_ns" in raw_df.columns:
        raw_df["Time_ms"] = raw_df["Time_ns"] / 1e6

    assert len(raw_df) == 3960, f"Esperadas 3960 linhas brutas, obtidas {len(raw_df)}"
    assert len(sum_df) == 132, f"Esperadas 132 linhas de resumo, obtidas {len(sum_df)}"
    assert raw_df.isnull().sum().sum() == 0, "Existem valores nulos nos resultados brutos!"
    print(f"[OK] Auditoria concluída: {len(raw_df)} execuções brutas (33 combinações x 30 repetições x 4 ficheiros).")
    return raw_df, sum_df


# ==============================================================================
# 4. ANÁLISE ESTATÍSTICA FORMAL (SHAPIRO, WILCOXON, MWU, LEVENE, SPEARMAN)
# ==============================================================================
def run_statistical_tests(raw_df, sum_df):
    shapiro_rows = []
    for (machine, lang, scen, pat), grp in raw_df.groupby(["Machine", "Language", "Scenario", "Pattern"]):
        times = grp["Time_ms"].values
        stat_w, p_val = stats.shapiro(times)
        shapiro_rows.append({
            "Machine": machine,
            "Language": lang,
            "Scenario": scen,
            "Pattern": pat,
            "N": len(times),
            "Median_ms": np.median(times),
            "IQR_ms": np.percentile(times, 75) - np.percentile(times, 25),
            "Shapiro_W": stat_w,
            "Shapiro_p": p_val,
            "Non_Normal_005": p_val < 0.05,
            "Skewness": float(stats.skew(times))
        })
    shapiro_df = pd.DataFrame(shapiro_rows)
    shapiro_df.to_csv(os.path.join(TAB_DIR, "shapiro_wilk.csv"), index=False)

    pairs = [
        ("MasterWorker", "ForkJoin"),
        ("Sequential", "MasterWorker"),
        ("Sequential", "ForkJoin")
    ]
    wilcoxon_frames = []
    for p1, p2 in pairs:
        rows = []
        for (machine, lang, scen), grp in raw_df.groupby(["Machine", "Language", "Scenario"]):
            piv = grp.pivot(index="Run", columns="Pattern", values="Time_ms").dropna()
            x, y = piv[p1].values, piv[p2].values
            stat_w, p_val = stats.wilcoxon(x, y, alternative="two-sided")
            r_rb, mag_r = rank_biserial_wilcoxon(x, y)
            med1, med2 = np.median(x), np.median(y)
            faster = p1 if med1 < med2 else p2
            ratio = max(med1, med2) / min(med1, med2)
            rows.append({
                "Machine": machine,
                "Language": lang,
                "Scenario": scen,
                "Comparison": f"{p1}_vs_{p2}",
                "Family_m": 44,
                "Median_A_ms": med1,
                "Median_B_ms": med2,
                "Faster_Pattern": faster,
                "Speed_Ratio": ratio,
                "Wilcoxon_W": stat_w,
                "p_raw": p_val,
                "Rank_Biserial_r": r_rb,
                "Effect_Mag_r": mag_r
            })
        fam_df = pd.DataFrame(rows)
        fam_df["p_holm"] = holm_bonferroni(fam_df["p_raw"].values)
        fam_df["Sig_Holm_005"] = fam_df["p_holm"] < 0.05
        wilcoxon_frames.append(fam_df)

    wilcoxon_df = pd.concat(wilcoxon_frames, ignore_index=True)
    wilcoxon_df.to_csv(os.path.join(TAB_DIR, "stats_patterns_wilcoxon.csv"), index=False)

    lang_rows = []
    for (machine, scen, pat), grp in raw_df.groupby(["Machine", "Scenario", "Pattern"]):
        t_java = grp[grp["Language"] == "Java"]["Time_ms"].values
        t_cs = grp[grp["Language"] == "CSharp"]["Time_ms"].values
        u_stat, p_val = stats.mannwhitneyu(t_java, t_cs, alternative="two-sided")
        delta, mag = cliffs_delta(t_cs, t_java)
        med_j, med_c = np.median(t_java), np.median(t_cs)
        lang_rows.append({
            "Dimension": "Language (CSharp vs Java)",
            "Family_m": 66,
            "Context": machine,
            "Scenario": scen,
            "Pattern": pat,
            "Median_Java_ms": med_j,
            "Median_CSharp_ms": med_c,
            "Faster_Group": "Java" if med_j < med_c else "CSharp",
            "Ratio_CS_over_Java": med_c / med_j,
            "MWU_U": u_stat,
            "p_raw": p_val,
            "Cliffs_Delta": delta,
            "Effect_Mag": mag
        })
    mwu_lang_df = pd.DataFrame(lang_rows)
    mwu_lang_df["p_holm"] = holm_bonferroni(mwu_lang_df["p_raw"].values)
    mwu_lang_df["Sig_Holm_005"] = mwu_lang_df["p_holm"] < 0.05
    mwu_lang_df.to_csv(os.path.join(TAB_DIR, "stats_mwu_java_vs_csharp.csv"), index=False)

    mach_rows = []
    for (lang, scen, pat), grp in raw_df.groupby(["Language", "Scenario", "Pattern"]):
        t_desk = grp[grp["Machine"] == "Desktop"]["Time_ms"].values
        t_lap = grp[grp["Machine"] == "Laptop"]["Time_ms"].values
        u_stat, p_val = stats.mannwhitneyu(t_desk, t_lap, alternative="two-sided")
        delta, mag = cliffs_delta(t_lap, t_desk)
        med_d, med_l = np.median(t_desk), np.median(t_lap)
        mach_rows.append({
            "Dimension": "Machine (Laptop vs Desktop)",
            "Family_m": 66,
            "Context": lang,
            "Scenario": scen,
            "Pattern": pat,
            "Median_Desktop_ms": med_d,
            "Median_Laptop_ms": med_l,
            "Faster_Group": "Desktop" if med_d < med_l else "Laptop",
            "Ratio_Lap_over_Desk": med_l / med_d,
            "MWU_U": u_stat,
            "p_raw": p_val,
            "Cliffs_Delta": delta,
            "Effect_Mag": mag
        })
    mwu_mach_df = pd.DataFrame(mach_rows)
    mwu_mach_df["p_holm"] = holm_bonferroni(mwu_mach_df["p_raw"].values)
    mwu_mach_df["Sig_Holm_005"] = mwu_mach_df["p_holm"] < 0.05
    mwu_mach_df.to_csv(os.path.join(TAB_DIR, "stats_mwu_desktop_vs_laptop.csv"), index=False)

    rq2_rows = []
    for (lang, scen, pat), grp in raw_df.groupby(["Language", "Scenario", "Pattern"]):
        d_grp = grp[grp["Machine"] == "Desktop"].sort_values("Run")
        l_grp = grp[grp["Machine"] == "Laptop"].sort_values("Run")
        lev_stat, lev_p = stats.levene(d_grp["Time_ms"].values, l_grp["Time_ms"].values, center="median")
        rho_d, p_rho_d = stats.spearmanr(d_grp["Run"].values, d_grp["Time_ms"].values)
        rho_l, p_rho_l = stats.spearmanr(l_grp["Run"].values, l_grp["Time_ms"].values)
        s_d = sum_df[(sum_df["Machine"] == "Desktop") & (sum_df["Language"] == lang) &
                     (sum_df["Scenario"] == scen) & (sum_df["Pattern"] == pat)].iloc[0]
        s_l = sum_df[(sum_df["Machine"] == "Laptop") & (sum_df["Language"] == lang) &
                     (sum_df["Scenario"] == scen) & (sum_df["Pattern"] == pat)].iloc[0]
        rq2_rows.append({
            "Language": lang,
            "Scenario": scen,
            "Pattern": pat,
            "Desktop_CV_Pct": s_d["CV_Pct"],
            "Laptop_CV_Pct": s_l["CV_Pct"],
            "Desktop_Rel_IQR_Pct": s_d["Rel_IQR_Pct"],
            "Laptop_Rel_IQR_Pct": s_l["Rel_IQR_Pct"],
            "Desktop_Eff_Pct": s_d["Efficiency_Pct"],
            "Laptop_Eff_Pct": s_l["Efficiency_Pct"],
            "Levene_BF_Stat": lev_stat,
            "Levene_p_raw": lev_p,
            "Desktop_Spearman_rho": rho_d,
            "Desktop_Spearman_p": p_rho_d,
            "Laptop_Spearman_rho": rho_l,
            "Laptop_Spearman_p": p_rho_l
        })
    rq2_df = pd.DataFrame(rq2_rows)
    rq2_df["Levene_p_holm"] = holm_bonferroni(rq2_df["Levene_p_raw"].values)
    rq2_df.to_csv(os.path.join(TAB_DIR, "stats_rq2_variance_throttling.csv"), index=False)

    print("[STATS] Todos os testes estatísticos exportados para 'analysis_output/tables/'.")
    return shapiro_df, wilcoxon_df, mwu_lang_df, mwu_mach_df, rq2_df


# ==============================================================================
# 5. EXPORTAÇÃO DE TABELAS LATEX PRONTAS PARA O ARTIGO
# ==============================================================================
def export_latex_tables(sum_df, wilcoxon_df, mwu_lang_df):
    tex_path = os.path.join(TAB_DIR, "latex_tables.tex")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write("% Tabelas geradas automaticamente por analyze_results.py\n\n")

        f.write("% --- TABELA 1: MEDIANA (ms) E SPEEDUP POR CENÁRIO ---\n")
        f.write("\\begin{table*}[t]\n\\centering\n\\scriptsize\n")
        f.write("\\caption{Median execution time (ms) and speedup ($S = T_{\\text{seq}}/T_{\\text{par}}$) across all 11 benchmark scenarios ($N=30$ runs per combination).}\n")
        f.write("\\label{tab:results_summary}\n")
        f.write("\\begin{tabular}{l l r | r r r | r r r}\n\\toprule\n")
        f.write("\\textbf{Scenario} & \\textbf{Target} & \\textbf{Hashes} & "
                "\\multicolumn{3}{c|}{\\textbf{Desktop (28 Threads) — Java / C\\#}} & "
                "\\multicolumn{3}{c}{\\textbf{Laptop (8 Threads) — Java / C\\#}} \\\\\n")
        f.write(" & & & \\textbf{Seq (ms)} & \\textbf{MW ($S$)} & \\textbf{FJ ($S$)} & "
                "\\textbf{Seq (ms)} & \\textbf{MW ($S$)} & \\textbf{FJ ($S$)} \\\\\n\\midrule\n")

        for scen in SCENARIO_ORDER:
            sub = sum_df[sum_df["Scenario"] == scen]
            meta = sub.iloc[0]
            short_s = scen.split("_")[0]
            hashes_m = meta["HashesEvaluated"] / 1e6

            def fmt_cell(machine, pattern, is_seq=False):
                j_row = sub[(sub["Machine"] == machine) & (sub["Language"] == "Java") & (sub["Pattern"] == pattern)].iloc[0]
                c_row = sub[(sub["Machine"] == machine) & (sub["Language"] == "CSharp") & (sub["Pattern"] == pattern)].iloc[0]
                if is_seq:
                    return f"{j_row['Median_ms']:.1f} / {c_row['Median_ms']:.1f}"
                return f"{j_row['Speedup']:.2f}$\\times$ / {c_row['Speedup']:.2f}$\\times$"

            f.write(f"{short_s} & \\texttt{{{meta['Password']}}} & {hashes_m:.2f}M & "
                    f"{fmt_cell('Desktop', 'Sequential', True)} & {fmt_cell('Desktop', 'MasterWorker')} & {fmt_cell('Desktop', 'ForkJoin')} & "
                    f"{fmt_cell('Laptop', 'Sequential', True)} & {fmt_cell('Laptop', 'MasterWorker')} & {fmt_cell('Laptop', 'ForkJoin')} \\\\\n")

        f.write("\\bottomrule\n\\end{tabular}\n\\end{table*}\n\n")

        f.write("% --- TABELA 2: WILCOXON SIGNED-RANK (MASTER-WORKER VS FORK-JOIN) ---\n")
        f.write("\\begin{table*}[t]\n\\centering\n\\scriptsize\n")
        f.write("\\caption{Paired Wilcoxon signed-rank test ($p_{\\text{Holm}}$, family $m=44$) and rank-biserial correlation ($r$) comparing Master/Worker vs. Fork/Join ($T_{\\text{MW}} - T_{\\text{FJ}}$). Positive $r > 0$ indicates Fork/Join is faster; negative $r < 0$ indicates Master/Worker is faster.}\n")
        f.write("\\label{tab:wilcoxon_mw_fj}\n")
        f.write("\\begin{tabular}{l | c c | c c | c c | c c}\n\\toprule\n")
        f.write("\\textbf{Scenario} & \\multicolumn{2}{c|}{\\textbf{Desktop Java}} & \\multicolumn{2}{c|}{\\textbf{Desktop C\\#}} & "
                "\\multicolumn{2}{c|}{\\textbf{Laptop Java}} & \\multicolumn{2}{c}{\\textbf{Laptop C\\#}} \\\\\n")
        f.write(" & $p_{\\text{Holm}}$ & $r$ & $p_{\\text{Holm}}$ & $r$ & $p_{\\text{Holm}}$ & $r$ & $p_{\\text{Holm}}$ & $r$ \\\\\n\\midrule\n")

        mw_fj = wilcoxon_df[wilcoxon_df["Comparison"] == "MasterWorker_vs_ForkJoin"]
        for scen in SCENARIO_ORDER:
            short_s = scen.split("_")[0]
            cells = []
            for mach in ["Desktop", "Laptop"]:
                for lang in ["Java", "CSharp"]:
                    r = mw_fj[(mw_fj["Machine"] == mach) & (mw_fj["Language"] == lang) & (mw_fj["Scenario"] == scen)].iloc[0]
                    p_str = "$<.001$" if r["p_holm"] < 0.001 else f"{r['p_holm']:.3f}"
                    cells.append(f"{p_str} & {r['Rank_Biserial_r']:+.2f}")
            f.write(f"{short_s} & " + " & ".join(cells) + " \\\\\n")

        f.write("\\bottomrule\n\\end{tabular}\n\\end{table*}\n\n")

        f.write("% --- TABELA 3: MANN-WHITNEY U (JAVA VS C#) ---\n")
        f.write("\\begin{table*}[t]\n\\centering\n\\scriptsize\n")
        f.write("\\caption{Mann-Whitney U test ($p_{\\text{Holm}}$, family $m=66$) and Cliff's $\\delta$ comparing C\\# vs. Java execution times ($\\delta > 0$ indicates Java is faster). Ratio reports $\\text{Median}_{\\text{C\\#}} / \\text{Median}_{\\text{Java}}$.}\n")
        f.write("\\label{tab:mwu_java_csharp}\n")
        f.write("\\begin{tabular}{l | c c c | c c c | c c c | c c c}\n\\toprule\n")
        f.write("\\textbf{Scen.} & \\multicolumn{3}{c|}{\\textbf{Desktop MW}} & \\multicolumn{3}{c|}{\\textbf{Desktop FJ}} & "
                "\\multicolumn{3}{c|}{\\textbf{Laptop MW}} & \\multicolumn{3}{c}{\\textbf{Laptop FJ}} \\\\\n")
        f.write(" & Ratio & $p_{\\text{Holm}}$ & $\\delta$ & Ratio & $p_{\\text{Holm}}$ & $\\delta$ & "
                "Ratio & $p_{\\text{Holm}}$ & $\\delta$ & Ratio & $p_{\\text{Holm}}$ & $\\delta$ \\\\\n\\midrule\n")

        for scen in SCENARIO_ORDER:
            short_s = scen.split("_")[0]
            cells = []
            for mach in ["Desktop", "Laptop"]:
                for pat in ["MasterWorker", "ForkJoin"]:
                    r = mwu_lang_df[(mwu_lang_df["Context"] == mach) &
                                    (mwu_lang_df["Pattern"] == pat) &
                                    (mwu_lang_df["Scenario"] == scen)].iloc[0]
                    p_str = "$<.001$" if r["p_holm"] < 0.001 else f"{r['p_holm']:.3f}"
                    cells.append(f"{r['Ratio_CS_over_Java']:.2f}$\\times$ & {p_str} & {r['Cliffs_Delta']:+.2f}")
            f.write(f"{short_s} & " + " & ".join(cells) + " \\\\\n")

        f.write("\\bottomrule\n\\end{tabular}\n\\end{table*}\n")

    print(f"[LATEX] 3 Tabelas LaTeX exportadas para '{tex_path}'.")


# ==============================================================================
# 6. GERAÇÃO DOS GRÁFICOS CIENTÍFICOS (LEGENDAS EXTERNAS E CLARAS)
# ==============================================================================
def plot_fig1_boxplots(raw_df):
    """Figura 1: Boxplots de Tempo de Execução (escala log) com legenda externa no topo."""
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.7), sharex=True)
    configs = [
        ("Desktop", "Java", axes[0, 0]),
        ("Desktop", "CSharp", axes[0, 1]),
        ("Laptop", "Java", axes[1, 0]),
        ("Laptop", "CSharp", axes[1, 1]),
    ]
    patterns = ["Sequential", "MasterWorker", "ForkJoin"]
    offsets = [-0.26, 0.0, 0.26]
    width = 0.22
    short_labels = [s.split("_")[0] for s in SCENARIO_ORDER]

    for machine, lang, ax in configs:
        sub = raw_df[(raw_df["Machine"] == machine) & (raw_df["Language"] == lang)]
        threads = sub["Threads"].iloc[0]
        lang_disp = "C#" if lang == "CSharp" else "Java"

        for pat, offset in zip(patterns, offsets):
            data_per_scen = [
                sub[(sub["Scenario"] == s) & (sub["Pattern"] == pat)]["Time_ms"].values
                for s in SCENARIO_ORDER
            ]
            positions = np.arange(len(SCENARIO_ORDER)) + offset
            ax.boxplot(
                data_per_scen,
                positions=positions,
                widths=width,
                patch_artist=True,
                showfliers=True,
                flierprops=dict(marker="o", markersize=1.8, alpha=0.5, markeredgecolor=PALETTE[pat]),
                medianprops=dict(color="black", linewidth=0.9),
                boxprops=dict(facecolor=PALETTE[pat], alpha=0.78, linewidth=0.5),
                whiskerprops=dict(linewidth=0.5),
                capprops=dict(linewidth=0.5)
            )

        ax.set_yscale("log")
        ax.set_title(f"{machine} ({threads}T) — {lang_disp}", fontweight="bold", pad=4)
        ax.set_xticks(np.arange(len(SCENARIO_ORDER)))
        ax.set_xticklabels(short_labels, rotation=35)
        if ax in [axes[0, 0], axes[1, 0]]:
            ax.set_ylabel("Time (ms) [log]")
        if ax in [axes[1, 0], axes[1, 1]]:
            ax.set_xlabel("Scenario (C01–C11)")

    handles = [
        Patch(facecolor=PALETTE["Sequential"], alpha=0.78, edgecolor="black", linewidth=0.5, label="Sequential"),
        Patch(facecolor=PALETTE["MasterWorker"], alpha=0.78, edgecolor="black", linewidth=0.5, label="Master/Worker (chunk=50k)"),
        Patch(facecolor=PALETTE["ForkJoin"], alpha=0.78, edgecolor="black", linewidth=0.5, label="Fork/Join (thresh=20k, windowed)")
    ]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=True, bbox_to_anchor=(0.5, 1.0))

    fig.tight_layout(rect=[0, 0, 1, 0.92])
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(FIG_DIR, f"fig1_boxplots_execution_time.{ext}"))
    plt.close(fig)
    print("[PLOT] Figura 1 (Boxplots) guardada.")


def plot_fig2_speedup_efficiency(sum_df):
    """Figura 2: Curvas de Speedup e Eficiência (%) com legenda externa e distinção clara Java vs C#."""
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 4.8), sharex=True)

    scen_sorted = (
        sum_df[["Scenario", "HashesEvaluated"]]
        .drop_duplicates()
        .sort_values("HashesEvaluated")["Scenario"]
        .tolist()
    )
    short_sorted = [s.split("_")[0] for s in scen_sorted]
    x = np.arange(len(scen_sorted))

    configs = [
        ("Desktop", 28, axes[0, 0], axes[1, 0]),
        ("Laptop", 8, axes[0, 1], axes[1, 1])
    ]

    # Estilo bem distinto: Java = linha sólida + marcador cheio | C# = linha tracejada + marcador branco
    style_map = {
        ("Java", "MasterWorker"):   dict(color=PALETTE["MasterWorker"], ls="-",  marker="o", mfc=PALETTE["MasterWorker"], label="Java — Master/Worker"),
        ("CSharp", "MasterWorker"): dict(color=PALETTE["MasterWorker"], ls="--", marker="o", mfc="white",               label="C# — Master/Worker"),
        ("Java", "ForkJoin"):       dict(color=PALETTE["ForkJoin"],     ls="-",  marker="s", mfc=PALETTE["ForkJoin"],     label="Java — Fork/Join"),
        ("CSharp", "ForkJoin"):     dict(color=PALETTE["ForkJoin"],     ls="--", marker="s", mfc="white",               label="C# — Fork/Join"),
    }

    for machine, threads, ax_sp, ax_eff in configs:
        sub = sum_df[sum_df["Machine"] == machine]

        for (lang, pat), st in style_map.items():
            df_p = sub[(sub["Language"] == lang) & (sub["Pattern"] == pat)].set_index("Scenario").loc[scen_sorted]
            ax_sp.plot(x, df_p["Speedup"], linestyle=st["ls"], marker=st["marker"],
                       markerfacecolor=st["mfc"], markeredgecolor=st["color"], markeredgewidth=1.0,
                       markersize=4.0, color=st["color"], linewidth=1.35)
            ax_eff.plot(x, df_p["Efficiency_Pct"], linestyle=st["ls"], marker=st["marker"],
                        markerfacecolor=st["mfc"], markeredgecolor=st["color"], markeredgewidth=1.0,
                        markersize=4.0, color=st["color"], linewidth=1.35)

        ax_sp.axhline(1.0, color="black", linestyle=":", linewidth=1.0)
        ax_sp.set_title(f"{machine} ({threads}T) — Speedup", fontweight="bold", pad=4)
        ax_sp.set_ylabel("Speedup ($T_{\\text{seq}}/T_{\\text{par}}$)")

        ax_eff.set_title(f"{machine} ({threads}T) — Efficiency", fontweight="bold", pad=4)
        ax_eff.set_ylabel("Efficiency ($S/N$) [%]")
        ax_eff.set_xlabel("Scenarios Ordered by Increasing HashesEvaluated")
        ax_eff.set_xticks(x)
        ax_eff.set_xticklabels(short_sorted, rotation=35)

    legend_handles = [
                         Line2D([0], [0], color=st["color"], linestyle=st["ls"], marker=st["marker"],
                                markerfacecolor=st["mfc"], markeredgecolor=st["color"], markeredgewidth=1.0,
                                markersize=4.5, linewidth=1.4, label=st["label"])
                         for st in style_map.values()
                     ] + [
                         Line2D([0], [0], color="black", linestyle=":", linewidth=1.0, label="Sequential Baseline (1.0x)")
                     ]

    fig.legend(handles=legend_handles, loc="upper center", ncol=3, frameon=True,
               handlelength=2.8, bbox_to_anchor=(0.5, 1.01))
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(FIG_DIR, f"fig2_speedup_efficiency_curves.{ext}"))
    plt.close(fig)
    print("[PLOT] Figura 2 (Speedup e Eficiência com legenda externa) guardada.")


def plot_fig3_throughput_comparison(raw_df):
    """Figura 3: Throughput Mediano (MHash/s) com IQR (Q1-Q3) e legenda externa no topo."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.5), sharey=True)

    scen_sorted = (
        raw_df[["Scenario", "HashesEvaluated"]]
        .drop_duplicates()
        .sort_values("HashesEvaluated")["Scenario"]
        .tolist()
    )
    short_sorted = [s.split("_")[0] for s in scen_sorted]
    x_base = np.arange(len(scen_sorted), dtype=float)

    series_cfg = [
        ("Java",   "Sequential",   "-",  "^", PALETTE["Sequential"],   PALETTE["Sequential"],   -0.20, "Java — Sequential"),
        ("CSharp", "Sequential",   "--", "^", PALETTE["Sequential"],   "white",                 -0.12, "C# — Sequential"),
        ("Java",   "MasterWorker", "-",  "o", PALETTE["MasterWorker"], PALETTE["MasterWorker"], -0.04, "Java — Master/Worker"),
        ("CSharp", "MasterWorker", "--", "o", PALETTE["MasterWorker"], "white",                 +0.04, "C# — Master/Worker"),
        ("Java",   "ForkJoin",     "-",  "s", PALETTE["ForkJoin"],     PALETTE["ForkJoin"],     +0.12, "Java — Fork/Join"),
        ("CSharp", "ForkJoin",     "--", "s", PALETTE["ForkJoin"],     "white",                 +0.20, "C# — Fork/Join"),
    ]

    for ax, machine in zip(axes, ["Desktop", "Laptop"]):
        sub = raw_df[raw_df["Machine"] == machine].copy()
        threads = sub["Threads"].iloc[0]
        sub["TP_MHash_s"] = (sub["HashesEvaluated"] / 1e6) / (sub["Time_ms"] / 1000.0)

        for lang, pat, ls, marker, col, mfc, dodge, _ in series_cfg:
            grp = sub[(sub["Language"] == lang) & (sub["Pattern"] == pat)]
            stats_tp = grp.groupby("Scenario")["TP_MHash_s"].agg(
                med="median",
                q25=lambda s: np.percentile(s, 25),
                q75=lambda s: np.percentile(s, 75)
            ).loc[scen_sorted]

            yerr = np.vstack([stats_tp["med"] - stats_tp["q25"], stats_tp["q75"] - stats_tp["med"]])
            ax.errorbar(
                x_base + dodge, stats_tp["med"], yerr=yerr, linestyle=ls, marker=marker,
                markerfacecolor=mfc, markeredgecolor=col, markeredgewidth=0.9,
                markersize=3.5, linewidth=1.15, capsize=1.8, elinewidth=0.7, color=col
            )

        ax.set_title(f"{machine} ({threads}T) — Throughput (IQR)", fontweight="bold", pad=4)
        ax.set_xticks(x_base)
        ax.set_xticklabels(short_sorted, rotation=35)
        ax.set_xlabel("Scenarios Ordered by HashesEvaluated")

    axes[0].set_ylabel("Throughput (MHash/s)")

    legend_handles = [
        Line2D([0], [0], color=col, linestyle=ls, marker=marker,
               markerfacecolor=mfc, markeredgecolor=col, markeredgewidth=0.9,
               markersize=4.2, linewidth=1.3, label=lbl)
        for _, _, ls, marker, col, mfc, _, lbl in series_cfg
    ]
    fig.legend(handles=legend_handles, loc="upper center", ncol=3, frameon=True,
               handlelength=2.8, bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout(rect=[0, 0, 1, 0.85])
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(FIG_DIR, f"fig3_throughput_scaling.{ext}"))
    plt.close(fig)
    print("[PLOT] Figura 3 (Throughput com legenda externa) guardada.")


def plot_fig4_overhead_early_exit(sum_df):
    """Figura 4: Impacto do trabalho efetivo (HashesEvaluated) no Fork/Join com legenda externa."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.3), sharey=True)
    window_sizes = {"Desktop": 8 * 28 * 20000, "Laptop": 8 * 8 * 20000}

    for ax, machine in zip(axes, ["Desktop", "Laptop"]):
        sub = sum_df[(sum_df["Machine"] == machine) & (sum_df["Pattern"].isin(["MasterWorker", "ForkJoin"]))]
        piv = sub.pivot(index=["Scenario", "Language", "HashesEvaluated"],
                        columns="Pattern", values="Median_ms").reset_index()
        piv["FJ_to_MW_Ratio"] = piv["ForkJoin"] / piv["MasterWorker"]

        for lang, marker, mfc, default_offset in [
            ("Java", "o", PALETTE["Java"], (4, -9)),
            ("CSharp", "s", "white", (4, 4)),
        ]:
            d = piv[piv["Language"] == lang].sort_values("HashesEvaluated")
            ax.scatter(d["HashesEvaluated"], d["FJ_to_MW_Ratio"], s=36, marker=marker,
                       facecolor=mfc, edgecolor=PALETTE[lang], linewidth=1.1, zorder=3)
            for _, row in d.iterrows():
                short_s = row["Scenario"].split("_")[0]
                if short_s in ["C01", "C02", "C03", "C05", "C08", "C11"]:
                    offset = default_offset
                    if machine == "Laptop" and short_s == "C02" and lang == "CSharp":
                        offset = (5, -9)
                    elif machine == "Laptop" and short_s == "C02" and lang == "Java":
                        offset = (-18, 4)
                    elif short_s == "C01" and lang == "Java":
                        offset = (5, -4)
                    ax.annotate(short_s, (row["HashesEvaluated"], row["FJ_to_MW_Ratio"]),
                                textcoords="offset points", xytext=offset, fontsize=6.5)

        w_sz = window_sizes[machine]
        ax.axvline(w_sz, color="#555555", linestyle=":", linewidth=1.1)
        ax.axhline(1.0, color="black", linestyle="--", linewidth=0.9)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(f"{machine} (1st Window = {w_sz / 1e6:.2f}M)", fontweight="bold", pad=4)
        ax.set_xlabel("Effective Work: HashesEvaluated [log]")

    axes[0].set_ylabel("Median Time Ratio ($T_{\\text{FJ}} / T_{\\text{MW}}$) [log]")

    legend_handles = [
        Line2D([0], [0], color="none", marker="o", markerfacecolor=PALETTE["Java"],
               markeredgecolor=PALETTE["Java"], markersize=5, label="Java"),
        Line2D([0], [0], color="none", marker="s", markerfacecolor="white",
               markeredgecolor=PALETTE["CSharp"], markeredgewidth=1.1, markersize=5, label="C#"),
        Line2D([0], [0], color="black", linestyle="--", linewidth=0.9, label="Parity ($T_{\\text{FJ}} = T_{\\text{MW}}$)"),
        Line2D([0], [0], color="#555555", linestyle=":", linewidth=1.1, label="1st FJ Window Size")
    ]
    fig.legend(handles=legend_handles, loc="upper center", ncol=4, frameon=True,
               handlelength=2.4, bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout(rect=[0, 0, 1, 0.89])
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(FIG_DIR, f"fig4_forkjoin_overhead_windows.{ext}"))
    plt.close(fig)
    print("[PLOT] Figura 4 (Overhead Fork/Join com legenda externa) guardada.")


def plot_fig5_rq3_charset_length(sum_df):
    """Figura 5 (RQ3): Crescimento exponencial do espaço vs. invariância do Throughput (legendas externas)."""
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))

    ax_space = axes[0]
    charsets = [("BASIC (36)", 36, "#1b9e77", "o"),
                ("MEDIUM (62)", 62, "#7570b3", "s"),
                ("COMPLEX (89)", 89, "#e7298a", "^")]
    lengths = np.array([4, 5, 6, 7])
    for label, sigma, col, mk in charsets:
        ax_space.plot(lengths, sigma ** lengths, marker=mk, markersize=4, linewidth=1.4, color=col, label=label)
    ax_space.set_yscale("log")
    ax_space.set_xticks(lengths)
    ax_space.set_xlabel("Password Length ($L$)")
    ax_space.set_ylabel("Search Space Size ($|\\Sigma|^L$) [log]")
    ax_space.set_title("RQ3: Search Space Growth", fontweight="bold", pad=4)
    ax_space.legend(loc="upper left", fontsize=6.8, frameon=True)

    ax_tp = axes[1]
    desk = sum_df[sum_df["Machine"] == "Desktop"]
    tp_styles = [
        ("Java",   "Sequential",   "-",  "^", PALETTE["Sequential"],   PALETTE["Sequential"],   "Java — Sequential"),
        ("CSharp", "Sequential",   "--", "^", PALETTE["Sequential"],   "white",                 "C# — Sequential"),
        ("Java",   "MasterWorker", "-",  "o", PALETTE["MasterWorker"], PALETTE["MasterWorker"], "Java — Master/Worker"),
        ("CSharp", "MasterWorker", "--", "o", PALETTE["MasterWorker"], "white",                 "C# — Master/Worker"),
    ]
    for lang, pat, ls, mk, col, mfc, _ in tp_styles:
        d = desk[(desk["Language"] == lang) & (desk["Pattern"] == pat)].set_index("Scenario").loc[SCENARIO_ORDER]
        ax_tp.plot(np.arange(len(SCENARIO_ORDER)), d["Median_Throughput_MHash_s"],
                   linestyle=ls, marker=mk, markerfacecolor=mfc, markeredgecolor=col,
                   markeredgewidth=0.9, markersize=3.8, linewidth=1.25, color=col)

    ax_tp.set_xticks(np.arange(len(SCENARIO_ORDER)))
    ax_tp.set_xticklabels([s.split("_")[0] for s in SCENARIO_ORDER], rotation=35)
    ax_tp.set_xlabel("Scenario\n(C01–C05: $L$=4; C06–C09: $L$=5; C10–C11: $L$=6,7)")
    ax_tp.set_ylabel("Desktop Throughput (MHash/s)")
    ax_tp.set_title("RQ3: Throughput Across Charsets", fontweight="bold", pad=4)

    tp_handles = [
        Line2D([0], [0], color=col, linestyle=ls, marker=mk,
               markerfacecolor=mfc, markeredgecolor=col, markeredgewidth=0.9,
               markersize=4.0, linewidth=1.3, label=lbl)
        for _, _, ls, mk, col, mfc, lbl in tp_styles
    ]
    fig.legend(handles=tp_handles, loc="upper center", ncol=2, frameon=True,
               handlelength=2.8, bbox_to_anchor=(0.73, 1.03))
    fig.tight_layout(rect=[0, 0, 1, 0.86])
    for ext in ["pdf", "png"]:
        fig.savefig(os.path.join(FIG_DIR, f"fig5_rq3_charset_length_scaling.{ext}"))
    plt.close(fig)
    print("[PLOT] Figura 5 (RQ3 com legendas limpas) guardada.")


# ==============================================================================
# 7. EXECUÇÃO PRINCIPAL
# ==============================================================================
def main():
    print("=== INICIANDO PIPELINE ESTATÍSTICO E GRÁFICO REVISTO ===")
    raw_df, sum_df = load_all_data()
    shapiro_df, wilcoxon_df, mwu_lang_df, mwu_mach_df, rq2_df = run_statistical_tests(raw_df, sum_df)
    export_latex_tables(sum_df, wilcoxon_df, mwu_lang_df)
    plot_fig1_boxplots(raw_df)
    plot_fig2_speedup_efficiency(sum_df)
    plot_fig3_throughput_comparison(raw_df)
    plot_fig4_overhead_early_exit(sum_df)
    plot_fig5_rq3_charset_length(sum_df)
    print("\n=== CONCLUÍDO COM SUCESSO ===")


if __name__ == "__main__":
    main()