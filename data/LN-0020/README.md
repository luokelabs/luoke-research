# LN-0020 Benchmark Data

Aggregated benchmark results accompanying **LN-0020** (`Nemotron 3 Diarization: Core AI vs. Core ML & ANE vs. GPU`).

- `benchmarks.csv`:
  - `coreml_vs_coreai`: Head-to-head comparison between Luoke Core AI int8 and FluidInference Core ML int8 (`fast32-split-w8a8`) across M3 Pro, M6, and iPhone 17 Pro Max, plus M6 8-bit activation ablations (`in`/`mix`/`io`) and same-network Core ML vs. Core AI / dual-ANE verification.
  - `ami16_quality` & `synth_quality`: Full 16-meeting AMI test set (NTT forced-alignment references, no collar, overlap included) pooled DER, speaker counting accuracy, and 3 synthetic clips.
  - `ane_vs_gpu`: Same-file ANE vs. GPU net energy per step, power rails, and 1x / 10x step latencies on M6 32 GB and iPhone 17 Pro Max.
  - `iphone_standalone_mem`, `contention_asr`, `iphone_roundtable`: 10-minute standalone iPhone `phys_footprint` trace, concurrent 1.7B ASR ANE contention, and Roundtable 1.18 s anti-flicker preview results.
