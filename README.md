# Parallel High-Pass Filter

HPC course project #2. Applies a high-pass (edge/sharpen) filter to a grayscale image,
implemented three times so the run times can be compared:

- `hpf_seq` - sequential
- `hpf_omp` - OpenMP (threads)
- `hpf_mpi` - MPI (processes)

Bonus: any odd kernel size works (3x3, 5x5, 7x7, ...), not just 3x3.

## The filter

Kernel from the project spec:

```
 0 -1  0
-1  4 -1
 0 -1  0
```

So each output pixel is `4*p - up - down - left - right`. The weights add up to 0, so flat
areas give 0 and edges give a large positive or negative value.

The result is mapped to a pixel with `clamp(result + 128, 0, 255)`, so flat areas come out
mid-gray (like the sample output in the spec) and edges come out lighter or darker.

Borders use replication: a neighbor outside the image is clamped to the nearest edge pixel.

For a kernel of size K (odd, at least 3) with r = K/2, the kernel is a cross: -1 along the
middle row and middle column, 4r in the center, 0 elsewhere. K = 3 gives the spec kernel.
K = 5:

```
 0  0 -1  0  0
 0  0 -1  0  0
-1 -1  8 -1 -1
 0  0 -1  0  0
 0  0 -1  0  0
```

## Files

```
common/          shared code
  image_io.*     loadImage / saveImage using stb_image (any JPG/PNG/BMP in, PNG out, grayscale)
  kernel.*       makeHighPassKernel(K)
  convolve.h     filterPixel() - computes one output pixel
  timer.h        nowMs()
  stb_image*.h   stb libraries (public domain)
sequential/      hpf_seq
openmp/          hpf_omp
mpi/             hpf_mpi
scripts/
  compare.py     compares two images pixel by pixel
  run_all.ps1    runs all versions over several kernel sizes / worker counts and checks the outputs
gui/app.py       desktop GUI for building and running (see below)
cmake/           omp_schedule.cmake, used to build the OpenMP schedule variants
data/input/      input images
data/output/     results (not in git)
report/          report material
```

All three versions use the same `filterPixel()` from `common/convolve.h` (the MPI version
uses it when running with one process; its workers do the same sum themselves). Only the
filter loop is timed; loading and saving the image are not.

## Sequential

```
hpf_seq <input image> <output.png> [kernel_size]
```

Loads the image, loops over every row and column calling `filterPixel`, saves the result and
prints e.g. `sequential 1080x608 K=3 time=11.4155 ms`. This output is the reference the other
two are compared against.

## OpenMP

```
hpf_omp <input image> <output.png> [kernel_size] [threads]
```

Same loop as the sequential version with `#pragma omp parallel for schedule(static)` on the
row loop. Each thread gets a block of rows. The input is only read and each thread writes
only its own rows, so no locks are needed. If `threads` is not given, OpenMP uses one thread
per logical core.

Output line: `openmp 1080x608 K=3 threads=8 time=1.64 ms`

We also compared other schedules (dynamic, guided, collapse(2), simd); see
[report/openmp_scheduling.md](report/openmp_scheduling.md). On our test laptop (i7-13620H,
which has fast and slow cores) dynamic and guided were 5-20% faster than static at 4+ threads.

## MPI

```
mpiexec -n <procs> hpf_mpi <input image> <output.png> [kernel_size]
```

Master/worker: rank 0 loads the image and handles all I/O, the other ranks are workers.

- With 1 process, rank 0 just runs the sequential loop.
- With more, rank 0 goes through the image pixel by pixel. For each pixel it sends the
  2K-1 values the cross kernel needs (the pixel, its column neighbors and its row
  neighbors, clamped at the borders) to a worker, round-robin, and posts an `MPI_Irecv`
  for the result. After each row it waits for that row's results with `MPI_Waitall`.
- Workers receive, compute `4r*center - neighbors`, clamp `+128`, and send the byte back.
  A message with `TAG_DONE` tells them to stop.

Output line: `mpi 1080x608 K=3 procs=4 time=114.096 ms`

The time is measured on rank 0 and includes all communication. Since every pixel needs two
messages, communication dominates and with 2+ processes this version is slower than the
sequential one.

## Building (Windows)

Needs Visual Studio 2026 with "Desktop development with C++". For `hpf_mpi`, also MS-MPI
(both `msmpisetup.exe` and `msmpisdk.msi`); without it CMake just skips `hpf_mpi`.

CMake comes with Visual Studio but isn't on PATH, so either use a Developer PowerShell or the
full path:

```powershell
$cmake = "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
& $cmake -S . -B build -G "Visual Studio 18 2026" -A x64
& $cmake --build build --config Release
```

Executables end up in `build\Release\`.

CMake also builds `hpf_omp_static`, `hpf_omp_dynamic16`, `hpf_omp_dynamic1` and
`hpf_omp_guided`. They are copies of `openmp/main.cpp` with only the `schedule(...)` clause
changed (made in the build folder by `cmake/omp_schedule.cmake`); the GUI uses them.

MinGW (MSYS2) also works: `pacman -S mingw-w64-x86_64-cmake mingw-w64-x86_64-ninja`, add
`C:\msys64\mingw64\bin` to PATH, then `cmake -S . -B build -G "Ninja Multi-Config"` and build
as above. That folder has to stay on PATH when running the programs (they need its DLLs).

## Running

Put images in `data\input\` (JPG, PNG or BMP; WebP isn't supported, convert it to PNG first).

```powershell
build\Release\hpf_seq.exe data\input\dune.png data\output\seq.png 3
build\Release\hpf_omp.exe data\input\dune.png data\output\omp.png 3 8
mpiexec -n 4 build\Release\hpf_mpi.exe data\input\dune.png data\output\mpi.png 3
python scripts\compare.py data\output\seq.png data\output\omp.png
```

`compare.py` needs Pillow (`pip install pillow`). It prints how many pixels differ and exits
with 0 if the images are identical.

To benchmark everything and check every output against the sequential one:

```powershell
scripts\run_all.ps1 -Image data\input\dune_large.png
scripts\run_all.ps1 -Image data\input\dune.png -Kernels 3,5 -Workers 1,2,4 -Repeats 5
```

Defaults are kernels 3,5,7, workers 1,2,4,8 and 3 repeats (the median is kept). Results are
also saved to `data\output\bench\results.csv`.

## Testing

- K = 3 gives a mostly gray image with light/dark edges; K = 5 gives thicker edges.
- Kernel size 4 -> `error: kernel size must be odd and >= 3`.
- Missing input file -> `error: cannot load <path>`.
- Thread count 0 -> `error: thread count must be >= 1`.
- OpenMP vs sequential: identical for K = 3, 5, 7 with 1, 2, 3, 4, 7, 8 and 16 threads, on both test images.
- MPI vs sequential: identical for K = 3, 5, 7 with 1 to 4 processes on `dune.png`, and
  with 1, 2 and 4 processes on `dune_large.png`.

## Results

`dune_large.png` (4320x2432), median of 5 runs, filter time only. Intel i7-13620H
(10 cores, 16 threads), GCC 16.2 (MinGW-w64), `-O3` (CMake Release). Speedup = sequential / OpenMP.

| K | Sequential | 1 thread | 2 threads | 4 threads | 8 threads | 16 threads |
|---|---|---|---|---|---|---|
| 3 | 82.5 ms | 83.4 ms (0.99x) | 42.7 ms (1.93x) | 24.4 ms (3.38x) | 18.8 ms (4.38x) | 14.8 ms (5.58x) |
| 5 | 188.0 ms | 188.0 ms (1.00x) | 96.3 ms (1.95x) | 59.1 ms (3.18x) | 39.4 ms (4.77x) | 33.6 ms (5.60x) |
| 7 | 337.8 ms | 340.4 ms (0.99x) | 174.0 ms (1.94x) | 103.0 ms (3.28x) | 71.2 ms (4.74x) | 51.2 ms (6.60x) |

- 1 thread is about the same as sequential, so the OpenMP overhead is small.
- 2 threads give almost exactly 2x.
- After 4 threads it levels off: the CPU has 6 performance cores and 4 slower efficiency
  cores, and 16 threads comes from hyper-threading. With static scheduling every thread
  gets the same number of rows, so the slowest core decides the time.
- Bigger kernels scale better (6.6x for K = 7) because there's more computation per pixel read.

MPI times can be added with `run_all.ps1` (see above).

## GUI

`gui/app.py` is a desktop app (Python + CustomTkinter) that builds the project and runs the
executables, so everything can be done without the command line. It doesn't do any filtering
itself.

Setup: Python 3.10+, then `python -m pip install -r gui\requirements.txt`. Start it with
`run_app.bat` (double-click), `.\run_app.ps1` or `python gui\app.py`.

- **Build Release** configures and builds each target separately (so a broken one doesn't
  stop the rest). **Show log** shows the compiler output.
- Pick an image (upload or from `data\input\`), a backend, the thread/process count, the
  OpenMP schedule and the kernel size (3 to 11). The kernel grid shows the actual weights.
- **Run** saves the output to `data\output\<image>_<backend>[_<schedule>]_k<K>[_n<workers>].png`.
- The viewer shows input and output side by side, or as a wipe (drag or use the arrow keys).
- The runs table lists every run with its time and speedup over the last sequential run
  with the same image and kernel.
- A backend is grayed out if it isn't built, has no `main()` yet, or (MPI) MS-MPI isn't installed.

## Third-party code

`stb_image.h` (v2.34) and `stb_image_write.h` (v1.19) by Sean Barrett,
https://github.com/nothings/stb, public domain. Used only for reading and writing image files.
