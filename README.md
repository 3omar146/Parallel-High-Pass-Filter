# Parallel High-Pass Filter

HPC course project #2. Applies a high-pass (edge/sharpen) filter to a grayscale image,
implemented three times so the run times can be compared:

- `hpf_seq` - sequential
- `hpf_omp` - OpenMP (threads)
- `hpf_mpi` - MPI (processes)

Bonus: any odd kernel size works (3x3, 5x5, 7x7, ...), not just 3x3.

## Quick start (running the submitted zip)

Nothing has to be compiled. The zip already contains Windows executables in `bin\`.

### Requirements

| What | Needed for | Notes |
|---|---|---|
| Windows 10/11, 64-bit | everything | the programs in `bin\` are x64 Windows builds |
| Python 3.10 or newer | the GUI | from https://www.python.org/downloads/ - tick **"Add python.exe to PATH"** during setup. The launcher also finds the `py` launcher if Python isn't on PATH. |
| Internet, first run only | the GUI | to install `customtkinter` and `pillow` (listed in `gui\requirements.txt`) |
| MS-MPI runtime (`msmpisetup.exe`) | the MPI backend only | from https://learn.microsoft.com/message-passing-interface/microsoft-mpi. Without it the GUI grays out MPI; Sequential and OpenMP still work. |

Visual Studio, CMake and the Visual C++ Redistributable are **not** needed to run the project.

### Steps

1. Extract the zip to any folder (paths with spaces are fine).
2. Double-click `run_app.bat`.
   - First run: a console window installs the two Python packages, then the GUI opens.
   - Later runs: the GUI opens straight away.
3. In the GUI: pick an image from `data\input\` (or **Upload Image...**), a backend
   (Sequential / OpenMP / MPI), the thread or process count, the OpenMP schedule and the kernel
   size, then press **Run**.
4. The output is shown next to the input and saved in `data\output\`. Every run is added to the
   runs table with its time and its speedup over the sequential run on the same image and kernel.

`run_app.ps1` does the same from PowerShell (`.\run_app.ps1`).

### What is in `bin\`

| File | What it is |
|---|---|
| `hpf_seq.exe` | sequential version |
| `hpf_omp.exe` | OpenMP version (`schedule(static)`) |
| `hpf_omp_static.exe`, `hpf_omp_dynamic16.exe`, `hpf_omp_dynamic1.exe`, `hpf_omp_guided.exe` | OpenMP with the other schedules, used by the GUI's Schedule menu |
| `hpf_mpi.exe` | MPI version |
| `msvcp140.dll`, `vcruntime140.dll`, `vcruntime140_1.dll` | Visual C++ runtime the programs need |
| `libomp140.x86_64.dll` | OpenMP runtime used by the OpenMP programs |

They are a Release build of this source (MSVC 19.51, `/O2`, OpenMP LLVM runtime), made with
the commands in [Building](#building-windows). The DLLs sit next to the programs, so Windows
loads them from `bin\` and nothing has to be installed.

If the project is built locally (**Build Release** in the GUI, or CMake), the GUI and
`run_all.ps1` use `build\Release\` instead and ignore `bin\`.

### If something goes wrong

- **"Python 3 was not found"**: install Python (see above) with "Add python.exe to PATH" ticked,
  then double-click `run_app.bat` again.
- **"Could not install the packages"**: no internet, or pip is blocked. Run
  `python -m pip install -r gui\requirements.txt` by hand and read the error.
- **Windows asks whether to run the file** (the zip came from the internet): choose **Run**, or
  right-click the zip > Properties > **Unblock** before extracting.
- **MPI is grayed out**: MS-MPI isn't installed. Install `msmpisetup.exe` and restart the GUI.

### Updating `bin\` after changing the code

Build Release (see [Building](#building-windows)), then copy the programs over:

```powershell
Copy-Item build\Release\hpf_*.exe bin\
```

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
bin/             prebuilt Windows x64 executables (Release build of this code) + runtime DLLs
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

Executables end up in `build\Release\`. Without a build, use the prebuilt copies in `bin\`
instead (same commands with `bin\` in place of `build\Release\`).

CMake also builds `hpf_omp_static`, `hpf_omp_dynamic16`, `hpf_omp_dynamic1` and
`hpf_omp_guided`. They are copies of `openmp/main.cpp` with only the `schedule(...)` clause
changed (made in the build folder by `cmake/omp_schedule.cmake`); the GUI uses them.

MinGW (MSYS2) also works: `pacman -S mingw-w64-x86_64-cmake mingw-w64-x86_64-ninja`, add
`C:\msys64\mingw64\bin` to PATH, then `cmake -S . -B build -G "Ninja Multi-Config"` and build
as above. That folder has to stay on PATH when running the programs (they need its DLLs).

## Running

Put images in `data\input\` (JPG, PNG or BMP; WebP isn't supported, convert it to PNG first).

```powershell
build\Release\hpf_seq.exe data\input\godzilla.jpg data\output\seq.png 3
build\Release\hpf_omp.exe data\input\godzilla.jpg data\output\omp.png 3 8
mpiexec -n 4 build\Release\hpf_mpi.exe data\input\godzilla.jpg data\output\mpi.png 3
python scripts\compare.py data\output\seq.png data\output\omp.png
```

`compare.py` needs Pillow (`pip install pillow`). It prints how many pixels differ and exits
with 0 if the images are identical.

To benchmark everything and check every output against the sequential one:

```powershell
scripts\run_all.ps1 -Image data\input\dune_large.png
scripts\run_all.ps1 -Image data\input\godzilla.jpg -Kernels 3,5 -Workers 1,2,4 -Repeats 5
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

Start it with `run_app.bat` (double-click) or `.\run_app.ps1`; both install the packages in
`gui\requirements.txt` if they are missing. `python gui\app.py` also works once they are installed.
The GUI runs the executables in `build\Release\` and falls back to `bin\` when the project
hasn't been built.

- **Build Release** configures and builds each target separately (so a broken one doesn't
  stop the rest). **Show log** shows the compiler output.
- Pick an image (upload or from `data\input\`), a backend, the thread/process count, the
  OpenMP schedule and the kernel size (3 to 11). The kernel grid shows the actual weights.
- **Run** saves the output to `data\output\<image>_<backend>[_<schedule>]_k<K>[_n<workers>].png`.
- The viewer shows input and output side by side, or as a wipe (drag or use the arrow keys).
- The runs table lists every run with its time and speedup over the last sequential run
  with the same image and kernel.
- A backend is grayed out if it has no executable in `build\Release\` or `bin\`, has no `main()` yet,
  or (MPI) MS-MPI isn't installed.

## Third-party code

`stb_image.h` (v2.34) and `stb_image_write.h` (v1.19) by Sean Barrett,
https://github.com/nothings/stb, public domain. Used only for reading and writing image files.
