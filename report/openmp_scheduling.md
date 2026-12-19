# OpenMP schedule comparison

We tested which OpenMP schedule is fastest for `hpf_omp`. On our laptop, `dynamic` and `guided`
were 5-20% faster than `static` at 4 or more threads. At 1-2 threads they were all the same.

## Variants

All variants run the same loop as `openmp/main.cpp` with the same `filterPixel`; only the
directive changes.

| Variant | Directive |
|---|---|
| `static` (what `openmp/main.cpp` uses) | `parallel for schedule(static)` |
| `dynamic, 16` | `parallel for schedule(dynamic, 16)` |
| `dynamic, 1` | `parallel for schedule(dynamic, 1)` |
| `guided` | `parallel for schedule(guided)` |
| `collapse(2)` | `parallel for collapse(2) schedule(static)` |
| `static` + inner `simd` | `static`, plus `omp simd` on the `x` loop |

## Setup

| | |
|---|---|
| Laptop | ASUS TUF Gaming F15 (FX507VU) |
| CPU | Intel Core i7-13620H (13th gen, hybrid): 10 cores, 16 logical processors |
| Performance cores | 6, with hyper-threading (12 logical processors); 2.4 GHz base, up to 4.9 GHz turbo |
| Efficiency cores | 4, no hyper-threading (4 logical processors); 1.8 GHz base, up to 3.6 GHz turbo |
| Cache | L2 9.5 MB in total, L3 24 MB shared |
| Memory | 16 GB DDR5 (2 × 8 GB, dual channel), running at 5200 MT/s |
| OS | Windows 11 Home, version 10.0.26300, 64-bit |
| Power | On AC power, "Turbo" power plan (ASUS Armoury Crate) |
| GPU | Not used: the filter runs on the CPU only |
| Compiler | GCC 16.2 (MinGW-w64, MSYS2), `-O3 -DNDEBUG -fopenmp` (the CMake Release flags) |
| Image | `data/input/dune_large.png`, 4320×2432 (dune.png upscaled 4×) |
| Timing | Filter loop only, `nowMs()`. Each value is the **median of 9 repetitions** inside one process |
| Check | Every variant's output was compared with the sequential output: identical in all 126 runs |

## Results

Speedup = sequential time / OpenMP time. Fastest in each row is in bold. Differences under
about 5% are noise (other programs were using 10-15% of the CPU).

### K = 3 (sequential: 85.0 ms)

| Threads | `static` | `dynamic, 16` | `dynamic, 1` | `guided` | `collapse(2)` | `static` + inner `simd` |
|---|---|---|---|---|---|---|
| 1 | 84.9 ms (1.00×) | 84.7 ms (1.00×) | 85.6 ms (0.99×) | **84.5 ms (1.01×)** | 88.0 ms (0.97×) | 84.8 ms (1.00×) |
| 2 | 42.7 ms (1.99×) | **42.5 ms (2.00×)** | 43.0 ms (1.98×) | 43.5 ms (1.96×) | 44.8 ms (1.90×) | 42.8 ms (1.99×) |
| 4 | 23.4 ms (3.63×) | 24.0 ms (3.54×) | **22.4 ms (3.80×)** | 25.5 ms (3.34×) | 26.5 ms (3.21×) | 24.3 ms (3.50×) |
| 6 | 20.5 ms (4.15×) | **16.6 ms (5.11×)** | 17.2 ms (4.93×) | 20.3 ms (4.18×) | 22.1 ms (3.85×) | 20.5 ms (4.15×) |
| 8 | 18.2 ms (4.67×) | 15.0 ms (5.67×) | **14.5 ms (5.86×)** | 15.5 ms (5.49×) | 18.3 ms (4.65×) | 17.6 ms (4.83×) |
| 12 | 13.9 ms (6.11×) | 13.6 ms (6.27×) | **12.4 ms (6.87×)** | 12.6 ms (6.73×) | 14.3 ms (5.93×) | 13.8 ms (6.15×) |
| 16 | 12.3 ms (6.94×) | 11.6 ms (7.34×) | 11.4 ms (7.45×) | **11.1 ms (7.67×)** | 12.7 ms (6.68×) | 12.5 ms (6.81×) |

### K = 5 (sequential: 189.5 ms)

| Threads | `static` | `dynamic, 16` | `dynamic, 1` | `guided` | `collapse(2)` | `static` + inner `simd` |
|---|---|---|---|---|---|---|
| 1 | 192.3 ms (0.99×) | 191.5 ms (0.99×) | 190.8 ms (0.99×) | 191.1 ms (0.99×) | **189.7 ms (1.00×)** | 192.0 ms (0.99×) |
| 2 | **97.3 ms (1.95×)** | 97.4 ms (1.95×) | 97.8 ms (1.94×) | 98.2 ms (1.93×) | 98.2 ms (1.93×) | 99.2 ms (1.91×) |
| 4 | 58.3 ms (3.25×) | **53.1 ms (3.57×)** | 53.4 ms (3.55×) | 54.1 ms (3.50×) | 54.5 ms (3.48×) | 57.4 ms (3.30×) |
| 6 | 41.9 ms (4.53×) | **38.9 ms (4.88×)** | 40.3 ms (4.71×) | 40.2 ms (4.71×) | 42.4 ms (4.47×) | 44.2 ms (4.29×) |
| 8 | 38.1 ms (4.98×) | 34.7 ms (5.47×) | 34.0 ms (5.58×) | **33.7 ms (5.63×)** | 37.2 ms (5.10×) | 38.9 ms (4.87×) |
| 12 | 31.4 ms (6.04×) | **28.9 ms (6.56×)** | 28.9 ms (6.55×) | 29.6 ms (6.41×) | 31.5 ms (6.01×) | 30.8 ms (6.16×) |
| 16 | 27.6 ms (6.87×) | 27.2 ms (6.97×) | 26.8 ms (7.06×) | **26.1 ms (7.25×)** | 27.9 ms (6.80×) | 28.1 ms (6.74×) |

### K = 7 (sequential: 347.9 ms)

| Threads | `static` | `dynamic, 16` | `dynamic, 1` | `guided` | `collapse(2)` | `static` + inner `simd` |
|---|---|---|---|---|---|---|
| 1 | 357.3 ms (0.97×) | 352.2 ms (0.99×) | 352.6 ms (0.99×) | 350.3 ms (0.99×) | **346.5 ms (1.00×)** | 350.7 ms (0.99×) |
| 2 | 177.9 ms (1.96×) | 180.6 ms (1.93×) | 179.2 ms (1.94×) | 182.6 ms (1.91×) | **174.5 ms (1.99×)** | 177.9 ms (1.96×) |
| 4 | 100.7 ms (3.45×) | 98.1 ms (3.55×) | **94.7 ms (3.67×)** | 99.6 ms (3.49×) | 102.4 ms (3.40×) | 99.3 ms (3.51×) |
| 6 | 77.0 ms (4.52×) | 75.0 ms (4.64×) | **72.8 ms (4.78×)** | 74.6 ms (4.66×) | 75.7 ms (4.60×) | 77.5 ms (4.49×) |
| 8 | 67.9 ms (5.12×) | **61.2 ms (5.69×)** | 61.7 ms (5.64×) | 65.1 ms (5.35×) | 66.1 ms (5.27×) | 68.7 ms (5.07×) |
| 12 | 57.6 ms (6.04×) | 52.9 ms (6.58×) | 54.1 ms (6.43×) | **50.7 ms (6.86×)** | 54.9 ms (6.34×) | 56.7 ms (6.13×) |
| 16 | 52.7 ms (6.61×) | 47.3 ms (7.35×) | 46.8 ms (7.43×) | **46.3 ms (7.52×)** | 49.1 ms (7.09×) | 50.9 ms (6.84×) |

## Findings

- At 1-2 threads all variants are about the same.
- At 4+ threads `dynamic` and `guided` beat `static` by about 5-20%, most at 6-8 threads
  (K = 3, 6 threads: 20.5 ms static vs 16.6 ms dynamic,16). They are within noise of each other.
- `collapse(2)` didn't help. 2432 rows is already much more than 16 threads.
- `simd` didn't help either; the compiler couldn't vectorize `filterPixel` (clamps and the inner kernel loop).
- Scaling flattens after 6 threads (about 6.6-7.7x at 16 threads).

Every row is the same amount of work, so in theory `static` is already balanced. But this CPU
has 6 fast performance cores and 4 slower efficiency cores, and 16 threads includes
hyper-threads. With `static` each thread gets the same number of rows, so the loop waits for
the slowest core. With `dynamic`/`guided` rows are handed out during the loop, so faster
cores take more rows. On a CPU where all cores are the same, `static` might do as well, so
it's worth re-running this on the machine used for the demo.

## How to reproduce

1. Run the sequential version a few times and take the median:
   ```powershell
   build\Release\hpf_seq.exe data\input\dune_large.png data\output\seq.png 5
   ```
2. Run OpenMP for each thread count:
   ```powershell
   foreach ($t in 1,2,4,8,16) { build\Release\hpf_omp.exe data\input\dune_large.png data\output\omp.png 5 $t }
   ```
3. To try another schedule, use the prebuilt variants (`hpf_omp_dynamic16`, `hpf_omp_dynamic1`,
   `hpf_omp_guided`) or the GUI's Schedule option, and repeat step 2.

Tips: keep the laptop plugged in with the Turbo/Best performance mode, run from a terminal
that's in the foreground (Windows throttles background windows; in our runs that made K = 7
about 520 ms instead of 350 ms), close heavy programs, and use the median of several runs.
