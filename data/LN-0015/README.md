# LN-0015 Data

- `benchmarks.csv`: Summary metrics for Muse Glimmer 1.5 30B on M6 32 GB Mac mini (macOS 27.0.1), including:
  - `main_cmp`: Head-to-head alternating comparison of pure GPU (MLX INT4 + default DFlash-2 chain) vs. best ANE setup (16-node tree drafting + 12-layer GPU pipelined prefill) across short (~170 tok), medium (553–1075 tok), and long (2160–3365 tok) prompts.
  - `category_decode`: Per-category decode speeds on the 16 short prompts.
  - `ablation_chain`: Plain and chain-drafting baselines with whole-machine memory delta above idle.
  - `tree_vs_chain`: 16-slot tree vs. chain drafting on the same ANE model.
  - `hybrid_prefill_sweep`: GPU layer split sweep (0 / 8 / 12 / 16 layers) on medium prompts.
  - `accuracy_380`: Paired pass counts on 380 fixed-seed items (GSM8K 100, CMMLU 134, HumanEval+ 82, IFEval 64).
