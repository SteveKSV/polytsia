"""Пайплайн експериментів: від сирих текстів до таблиць і діаграм.

Кроки (по порядку):
  eltec       завантажити ELTeC-ukr (git) і нарізати 500 фрагментів 450-800 слів -> data/eltec500.jsonl
  dataset     зібрати UA-LitEmo v2 (BRUK + ELTeC) і поділити за творами        -> data/ua_litemo_v2.jsonl
  plots       графіки розподілу набору даних за емоціями                        -> results/datasets/*.png
  classic     етап 1: базові моделі, класичне ML, нейромережі (CPU)             -> results/stage1_v3_classic.json
  transformers етап 1: трансформери, без навчання / probe / fine-tune (GPU)     -> results/stage1_v3_transformers.json
  merge       зведена таблиця, діаграми, попарний бутстреп                       -> results/stage1_v3_all.json, *.csv, *.png
  stage2      моделі в підборі текстів                                          -> results/stage2_v3.json
  stage3      метод підбору проти baseline-стратегій                            -> results/stage3_*.json

Приклади:
  python run_pipeline.py                         # усе, крім eltec/dataset (дані вже в data/)
  python run_pipeline.py --steps classic merge stage2
  python run_pipeline.py --steps eltec dataset   # відтворити набір даних з нуля
  python run_pipeline.py --no-gpu                # пропустити трансформери
"""
import argparse
import glob
import os
import subprocess
import sys
import time

ELTEC_REPO = "https://github.com/COST-ELTeC/ELTeC-ukr.git"
ELTEC_COMMIT = "a8c3d71301cdba767e33551ff0099da1dc51681a"   # v0.5.0
ELTEC_DIR = "src/ELTeC-ukr"

ALL_STEPS = ["eltec", "dataset", "plots", "classic", "transformers", "merge", "stage2", "stage3"]
DEFAULT_STEPS = ["plots", "classic", "transformers", "merge", "stage2", "stage3"]


def run(cmd):
    print("\n$ " + " ".join(cmd), flush=True)
    t = time.time()
    subprocess.run(cmd, check=True)
    print(f"   ({time.time() - t:.0f} с)")


def step_eltec(a):
    if not os.path.isdir(ELTEC_DIR):
        run(["git", "clone", "--quiet", ELTEC_REPO, ELTEC_DIR])
    run(["git", "-C", ELTEC_DIR, "checkout", "--quiet", ELTEC_COMMIT])
    run([sys.executable, "dataset/extract_eltec.py", ELTEC_DIR, "data/eltec500.jsonl"])


def step_dataset(a):
    # мітки ELTeC беруться з data/labels_eltec.jsonl (розмітка: dataset/annotate.py, правила: ANNOTATION_GUIDE.md)
    run([sys.executable, "dataset/build_dataset.py"])


def step_plots(a):
    run([sys.executable, "plot_datasets.py"])


def step_classic(a):
    run([sys.executable, "stage1_classic_v3.py"])


def step_transformers(a):
    if a.no_gpu:
        print("\nтрансформери пропущено (--no-gpu)")
        return
    cmd = [sys.executable, "stage1_transformers_v3.py"]
    if a.quick:
        cmd += ["--quick", "--tag", "_quick"]
    if a.only:
        cmd += ["--only", *a.only]
    run(cmd)


def step_merge(a):
    run([sys.executable, "merge_v3.py"])


def step_stage2(a):
    run([sys.executable, "stage2_recsys_models.py", "--probs", "results/stage1_v3_all_test_probs.json",
         "--out", "results/stage2_v3.json"])


def step_stage3(a):
    found = sorted(glob.glob("data/analyzed_fragments_*_ft_v3.jsonl"))
    src = found[0] if found else "data/analyzed_fragments.jsonl"
    print(f"\nкорпус для етапу 3: {src}")
    run([sys.executable, "stage3_method_vs_baselines.py", "--fragments", src, "--tag", "v3"])


def main():
    p = argparse.ArgumentParser(description="Пайплайн експериментів «Полиця» (UA-LitEmo v2)")
    p.add_argument("--steps", nargs="+", choices=ALL_STEPS, default=DEFAULT_STEPS)
    p.add_argument("--no-gpu", action="store_true", help="не запускати трансформери")
    p.add_argument("--quick", action="store_true", help="швидка перевірка трансформерів (1 seed, 1 епоха)")
    p.add_argument("--only", nargs="*", help="лише вказані трансформери: tabularisai ukr_detect nli mbert xlmr")
    a = p.parse_args()

    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs("results", exist_ok=True)
    t0 = time.time()
    for s in ALL_STEPS:
        if s in a.steps:
            print(f"\n=== {s} ===")
            globals()["step_" + s](a)
    print(f"\nготово за {(time.time() - t0) / 60:.1f} хв; результати в results/")


if __name__ == "__main__":
    main()
