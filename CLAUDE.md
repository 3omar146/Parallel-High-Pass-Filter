# Parallel High-Pass Filter

HPC course project (Project #2). Sharpen/edge-detect an image with a high-pass
convolution kernel, implemented three ways: **Sequential**, **OpenMP**, **MPI**.
Bonus: support any odd kernel size, not only 3×3.

Base kernel from the spec:

```
 0 -1  0
-1  4 -1
 0 -1  0
```

## Course requirements (from "HPC Projects Fall 2026.pdf")

- All three are compulsory: Sequential, OpenMP, MPI. Parallelism is what gets evaluated.
- The number of threads/processes must be dynamic, and so must the input size.
- Test on a large variety of inputs with different numbers of nodes.
- Borders: zero padding or border replication; either is accepted.
- Image I/O: the course Drive has a template for reading/writing images; any other library is allowed.
- Deliverables: (1) source code; (2) report with the implementation and a description,
  screenshots of input and output, and a time comparison of the three approaches with a conclusion.
- Deadlines: LMS submission 19/12/2026 11:59 pm; discussions from 20/12/2026.
- Academic integrity: AI-generated code without authorization counts as cheating.

## Working rule for Claude

The team writes all implementation code into the files themselves. Claude does not
edit implementation files (`common/`, `sequential/`, `openmp/`, `mpi/`). When asked,
Claude may show simple example code in chat with an explanation, review code the team
wrote, point out bugs, and help with build setup, docs and the report outline.

## README rule

`README.md` documents everything done so far. Keep it current:
- When the OpenMP version is done, fill in README section 5 (how rows are split, the
  pragma, threads argument, sample output line), set its status to Done in the table at
  the top, move its row in section 9 from "planned" to real, and add its times to section 11.
- When the MPI version is done, do the same for README section 6 (partitioning, halo rows,
  Scatterv/Gatherv, timing breakdown).
- Any change to the CLI, build steps, file layout or design decisions must be reflected there too.

## Fixed design decisions

These hold for all three implementations, so their outputs must be byte-identical.

| Topic | Decision | Where |
|---|---|---|
| Language / build | C++17, CMake, MSVC (Visual Studio 18) on Windows | `CMakeLists.txt` |
| Image format | Input JPG/PNG/BMP via `stbi_load(..., 1)`; output always PNG via `stbi_write_png`. stb headers (public domain) live in `common/`; only `image_io.cpp` defines the `STB_*_IMPLEMENTATION` macros. WebP is not supported. | `common/image_io.*` |
| Color | Grayscale only; stb converts on load (1 channel requested). | `common/image_io.cpp` |
| Kernel (bonus) | Odd size `K >= 3`, radius `r = K/2`. Cross shape: `-1` on the center row and center column, center weight `4r`. `K = 3` gives exactly the spec kernel. Weights sum to 0, so flat regions give 0. | `common/kernel.*` |
| Borders | Replicate the edge pixel (clamp coordinates into the image). | `common/convolve.h` |
| Output mapping | `clamp(sum + 128, 0, 255)`. The +128 gives the mid-gray background seen in the spec's sample output. | `common/convolve.h` |
| Timing | `nowMs()` from `common/timer.h` (steady_clock, ms). Time the filter stage only (plus communication for MPI). Image load/save is excluded. | each `main.cpp` |

`filterPixel()` in `common/convolve.h` is the only place the convolution math lives.
Every implementation calls it; implementations differ only in how rows are divided.

## Layout

```
common/       image_io (stb load/save), kernel (build K×K), convolve.h (filterPixel), timer.h (nowMs), stb headers
sequential/   hpf_seq  – baseline and reference output
openmp/       hpf_omp  – shared-memory threads
mpi/          hpf_mpi  – distributed processes (built only if MPI is found)
scripts/      compare.py (pixel diff), run_all.ps1 (benchmark) – both still one-line stubs
gui/          app.py – desktop GUI (CustomTkinter) that builds and runs the executables; launch with run_app.bat
data/input/   input images (JPG/PNG/BMP)
data/output/  results (git-ignored)
report/       report and input/output screenshots
```

## Build and run

CMake is the copy bundled with Visual Studio (not on PATH):
`C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe`.

```powershell
cmake -S . -B build -G "Visual Studio 18 2026" -A x64
cmake --build build --config Release --target hpf_seq
build\Release\hpf_seq.exe data\input\dune.png data\output\seq.png 3
build\Release\hpf_omp.exe data\input\dune.png data\output\omp.png 3 8
mpiexec -n 4 build\Release\hpf_mpi.exe data\input\dune.png data\output\mpi.png 3
python scripts\compare.py data\output\seq.png data\output\omp.png
```

CLI for all three: `<input image> <output.png> [kernel_size=3]`. `hpf_omp` takes an
optional 4th argument, the thread count. MPI takes its process count from `mpiexec -n`.

MPI on Windows needs MS-MPI: both the runtime (`msmpisetup.exe`) and the SDK (`msmpisdk.msi`).
Without the SDK, CMake skips the `hpf_mpi` target with a warning.

## Implementation plans

### 0. Shared code (`common/`) — status: done

`loadImage`/`saveImage` (stb), `makeHighPassKernel`, `filterPixel`, `nowMs`.

### 1. Sequential (`sequential/main.cpp`) — status: done

1. Parse args, build kernel, load image.
2. Allocate output of the same size.
3. Start timer. Loop `y = 0..h-1`, `x = 0..w-1`:
   `out[y*w + x] = filterPixel(in, 0, w, h, kernel, x, y)`.
4. Stop timer, save, print `sequential WxH K=.. time=.. ms`.

Acceptance: output looks like the spec sample (gray background, edges light/dark).
This output is the reference that every other implementation is compared against.

### 2. OpenMP (`openmp/main.cpp`) — status: not started

1. Same setup as sequential. If a 4th arg is given, call `omp_set_num_threads(n)`.
2. Parallelize the **outer row loop** with `#pragma omp parallel for schedule(static)`.
   - The loop variable `y` is private automatically; declare `x` inside the loop so it is private too.
   - No race: input is read-only, and each thread writes only its own output rows.
     No `critical`, `atomic` or reduction needed.
3. Time with `omp_get_wtime()` or `nowMs()` around the parallel region only.
4. Print `openmp WxH K=.. threads=.. time=.. ms` using `omp_get_max_threads()`.
5. Experiments for the report:
   - Thread counts 1, 2, 4, 8 (up to the core count). Speedup = `T_seq / T_omp`.
   - `schedule(static)` vs `schedule(dynamic, 16)`. The work per row is uniform, so static
     should win; dynamic shows the scheduling overhead.
   - Optional: `collapse(2)` needs OpenMP 3.0. MSVC's default `/openmp` is 2.0; CMake
     requests `/openmp:llvm` for this reason.

Acceptance: `compare.py` reports 0 differing pixels against `hpf_seq` for K = 3, 5, 7 and every thread count.

### 3. MPI (`mpi/main.cpp`) — status: not started

Row-block decomposition with halo rows. Rank 0 owns file I/O.

1. `MPI_Init`. Get `rank` and `size`. Every rank parses args and builds the kernel itself
   (it is tiny and deterministic, so there is no need to send it).
2. Rank 0 loads the image. `MPI_Bcast` `{width, height}` to all ranks.
3. **Partition rows.** Rank `i` owns `rows_i = h/size + (i < h%size ? 1 : 0)` rows,
   starting at `start_i = sum of rows_j for j < i`. This handles `h % size != 0`.
4. **Halo.** With radius `r = K/2`, rank `i` needs input rows
   `[max(0, start_i - r), min(h, start_i + rows_i + r))`.
   - Build `sendCounts[i]` and `displs[i]` (in bytes = rows × width) from that range.
     The ranges overlap, which `MPI_Scatterv` allows for the send buffer.
   - Rank 0 runs `MPI_Scatterv` from the full image; each rank receives into a local buffer.
5. **Filter locally.** For `y` in `[start_i, start_i + rows_i)` and every `x`:
   `local_out[(y - start_i)*w + x] = filterPixel(local_in, haloFirstRow, w, h, kernel, x, y)`.
   `filterPixel` clamps `y` to the whole image, then indexes from `haloFirstRow`, so the
   global top/bottom borders come out identical to the sequential version.
6. **Gather.** `MPI_Gatherv` with counts `rows_i × w` and displacements `start_i × w`
   (no halos) into the full output on rank 0. Rank 0 saves.
7. Timing with `MPI_Wtime()`, `MPI_Barrier` before the start:
   - `t_scatter`, `t_compute` (max over ranks via `MPI_Reduce(MPI_MAX)`), `t_gather`, `t_total`.
   - Rank 0 prints `mpi WxH K=.. procs=.. scatter=.. compute=.. gather=.. total=.. ms`.
8. Errors: on a failure in rank 0 (for example the file is missing), call `MPI_Abort`.
9. `MPI_Finalize`.

Pitfalls to avoid:
- No halo → visible seams at block edges. Halo size grows with `K` (bonus).
- `MPI_Scatter`/`MPI_Gather` need equal blocks, so they break when `h % size != 0`.
- More processes than rows: ranks with 0 rows must still take part in the collectives.

Acceptance: `compare.py` reports 0 differing pixels against `hpf_seq` for K = 3, 5, 7
and `-n` 1, 2, 3, 4, 8 (3 checks the uneven split).

### Benchmark and report

`scripts\run_all.ps1 -Image data\input\<img>.png` runs every implementation over
kernel sizes 3, 5, 7 and worker counts 1, 2, 4, 8, and checks each result with `compare.py`.
Use at least one large image (for example 4000×3000) so that compute dominates overhead.
Report table: image size × K × workers → time and speedup for OpenMP and MPI.

## Conventions

- Every C++ file starts with a one-line comment describing it and uses `using namespace std;`.
- Keep the convolution math only in `common/convolve.h`; never copy it into a `main.cpp`.
- Any change to borders, kernel or output mapping must keep all three outputs identical.
- Commits: author is the repo owner's git identity. Add no AI or Claude attribution
  (no `Co-Authored-By` trailer, no "Generated with" line) to commits or PRs.
