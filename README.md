# Parallel High-Pass Filter

High Performance Computing course project #2. The program sharpens an image with a
high-pass convolution filter. It is written three ways, so their run times can be compared:

| Implementation | Executable | Status |
|---|---|---|
| Sequential | `hpf_seq` | Done |
| OpenMP (shared-memory threads) | `hpf_omp` | Done |
| MPI (distributed processes) | `hpf_mpi` | Done |

Bonus: the kernel size is dynamic (any odd size: 3×3, 5×5, 7×7, ...), not fixed at 3×3.

---

## 1. What the filter does

A high-pass filter keeps the fine detail of an image (edges, texture, noise) and removes
the smooth parts. If a pixel has the same intensity as its neighbors, nothing happens.
If a pixel is brighter or darker than its neighbors, the difference is boosted.

### Convolution

Each output pixel is computed by centering the kernel on the input pixel,
multiplying each kernel weight by the pixel under it, and adding all the products.

The 3×3 kernel from the project spec:

```
 0 -1  0
-1  4 -1
 0 -1  0
```

For pixel `p` with neighbors up `u`, down `d`, left `l`, right `r`:

```
result = 4*p - u - d - l - r
```

- **Flat area** (all five pixels equal `v`): `4v - 4v = 0`, so there is no change.
- **Edge or detail**: the center differs from its neighbors, so the result is large
  (positive or negative).

This works because **the kernel weights add up to 0**.

### Output mapping

The raw result can be negative or above 255, but a pixel must be 0–255.
We add **128** and then clamp:

```
output = clamp(result + 128, 0, 255)
```

So "no change" becomes mid-gray (128), darker detail goes toward black, and brighter
detail toward white. This matches the gray look of the sample output in the project spec.

### Borders

At the image edge some neighbors fall outside the image. We use **border replication**:
an outside coordinate is clamped to the nearest edge pixel. For example, `x = -1` uses `x = 0`.
The project spec accepts either zero padding or border replication.

### Dynamic kernel size (bonus)

For an odd size `K` with radius `r = K / 2`, the kernel is a cross:
- `-1` on every cell of the center row and the center column,
- `4r` at the center (the number of `-1` cells),
- `0` everywhere else.

The weights still add up to 0. `K = 3` gives exactly the spec kernel, and `K = 5` gives:

```
 0  0 -1  0  0
 0  0 -1  0  0
-1 -1  8 -1 -1
 0  0 -1  0  0
 0  0 -1  0  0
```

Larger kernels look further out, so edges come out thicker and stronger, and each pixel takes more work.

---

## 2. Project structure

```
Parallel-High-Pass-Filter/
├── CMakeLists.txt          Build: hpf_common library + hpf_seq, hpf_omp, hpf_mpi, hpf_omp_<schedule>
├── cmake/omp_schedule.cmake  Makes the schedule copies of openmp/main.cpp (section 8)
├── README.md               This file
├── run_app.bat / .ps1      Double-click launchers for the desktop GUI
├── gui/
│   ├── app.py              Desktop GUI: build, run, compare (section 13)
│   └── requirements.txt    Python packages for the GUI
├── common/                 Code shared by all three implementations
│   ├── image_io.h / .cpp   Image struct, loadImage, saveImage (via stb_image)
│   ├── kernel.h / .cpp     Kernel struct, makeHighPassKernel(K)
│   ├── convolve.h          filterPixel: the convolution for one pixel
│   ├── timer.h             nowMs: current time in milliseconds
│   ├── stb_image.h         Third-party image decoder (public domain)
│   └── stb_image_write.h   Third-party PNG writer (public domain)
├── sequential/main.cpp     Sequential version (hpf_seq)
├── openmp/main.cpp         OpenMP version (hpf_omp)
├── mpi/main.cpp            MPI version (hpf_mpi)
├── scripts/
│   ├── compare.py          Compare two output images pixel by pixel (section 10)
│   └── run_all.ps1         Benchmark all versions and check every output (section 11)
├── data/
│   ├── input/              Put input images here
│   └── output/             Results are written here (ignored by git)
└── report/                 Report and screenshots
```

### Why the shared code is in `common/`

All three implementations do the **same per-pixel math**. They differ only in **how the
rows are divided** among workers. Keeping image loading, the kernel and the convolution
in one place gives two guarantees:

1. **Identical output.** Sequential, OpenMP and MPI produce byte-identical images, so the
   parallel versions can be checked against the sequential one.
2. **Fair timing.** Any time difference comes only from the parallelism, not from
   differences in the math.

---

## 3. Shared code (`common/`)

### `image_io.h` / `image_io.cpp`

```cpp
struct Image {
    int width = 0;
    int height = 0;
    vector<unsigned char> pixels;
};

Image loadImage(const string& path);
void saveImage(const string& path, const Image& image);
```

- An `Image` is grayscale: one byte per pixel, 0 = black, 255 = white.
- `pixels` is a flat (1D) array in **row-major** order: pixel `(x, y)` is at
  `pixels[y * width + x]`. One contiguous block is fast to loop over, and MPI can send
  whole rows with one pointer and a count.
- `loadImage` uses `stbi_load(..., 1)`, which reads JPG, PNG, BMP and more and converts them to grayscale.
  It throws `runtime_error("cannot load ...")` on failure.
- `saveImage` uses `stbi_write_png`, so **the output is always PNG**.
- `image_io.cpp` is the only file that defines `STB_IMAGE_IMPLEMENTATION` and
  `STB_IMAGE_WRITE_IMPLEMENTATION`. The stb code is compiled exactly once.

### `kernel.h` / `kernel.cpp`

```cpp
struct Kernel {
    int size = 0;
    vector<int> weights;
};

Kernel makeHighPassKernel(int size);
```

- `weights` is the K×K grid stored row-major: weight at row `ky`, column `kx` is `weights[ky * size + kx]`.
- `makeHighPassKernel(K)` builds the cross-shaped kernel described in section 1.
- K must be odd (a kernel needs a center pixel) and at least 3. Otherwise the function
  throws `invalid_argument("kernel size must be odd and >= 3")`.
- The weights are `int`, so the math is exact and every implementation gets the same result.

### `convolve.h`

```cpp
unsigned char filterPixel(const unsigned char* src, int firstRow, int width, int height,
                          const Kernel& kernel, int x, int y);
```

Computes one output pixel:
1. For every kernel cell `(kx, ky)` from `-r` to `+r`:
   - neighbor = `(clamp(x + kx), clamp(y + ky))` (border replication),
   - `sum += weight * neighbor`.
2. Return `clamp(sum + 128, 0, 255)`.

`firstRow` is the global row number of `src[0]`:
- **Sequential / OpenMP:** `src` is the whole image, so `firstRow = 0`.
- **Row-block split (any version that gives a process only part of the image):** the
  process would hold its block of rows plus a few extra rows above and below (halo rows),
  so `firstRow` is the global index of the first row it holds. `y` stays a global row
  number, and the function subtracts `firstRow` to find the row in the local buffer. That
  keeps the borders identical to the sequential version. The current MPI version does not
  split by rows (section 6); it calls `filterPixel` with `firstRow = 0` only when it runs
  with one process.

It is `inline` because it is defined in a header included by several `.cpp` files.

### `timer.h`

```cpp
double nowMs();
```

Returns the current time in milliseconds from `steady_clock`, which never jumps when the
system clock changes. Usage:

```cpp
double start = nowMs();
// ... filter loop ...
double elapsed = nowMs() - start;
```

Only the filter is timed. Image loading and saving are excluded, so the comparison
measures only the computation (plus communication for MPI).

---

## 4. Sequential implementation (`sequential/main.cpp`)

The baseline time and the reference output.

```
hpf_seq <input image> <output.png> [kernel_size]
```

Steps:
1. **Arguments.** At least input and output paths are required; otherwise it prints usage
   and exits with code 1. The kernel size is the optional 3rd argument (default 3).
2. **Setup.** Build the kernel with `makeHighPassKernel`, load the image with `loadImage`,
   and create an output image of the same size.
   The output is a separate buffer, because writing into the input would make later pixels
   read neighbors that were already filtered.
3. **Filter (timed).** Two nested loops, rows `y` outside and columns `x` inside, which
   follows memory order and is cache-friendly. Each pixel:
   ```cpp
   output.pixels[y * width + x] = filterPixel(input.pixels.data(), 0, width, height, kernel, x, y);
   ```
4. **Save and report.** Save with `saveImage` and print:
   ```
   sequential 1080x608 K=3 time=11.4155 ms
   ```
5. **Errors.** Everything is inside `try`/`catch`: a missing file, a bad kernel size or a
   non-numeric argument prints `error: <message>` and exits with code 1.

The OpenMP and MPI versions keep steps 1, 2 and 4 the same. They change only **how the rows in step 3 are divided**.

---

## 5. OpenMP implementation (`openmp/main.cpp`)

Same algorithm as the sequential version. The only change is that the **rows are split among threads**.

```
hpf_omp <input image> <output.png> [kernel_size=3] [threads]
```

Steps:
1. **Arguments.** Same as sequential, plus an optional 4th argument, the thread count.
   If it is given, `omp_set_num_threads(n)` sets it (it must be ≥ 1). If it is left out,
   OpenMP uses its default: one thread per logical core.
2. **Setup.** Same as sequential: build the kernel, load the image, allocate the output.
3. **Filter (timed).** The sequential double loop with one line added above it:
   ```cpp
   #pragma omp parallel for schedule(static)
   for (int y = 0; y < input.height; y++) {
       for (int x = 0; x < input.width; x++) {
           output.pixels[y * input.width + x] =
               filterPixel(input.pixels.data(), 0, input.width, input.height, kernel, x, y);
       }
   }
   ```
4. **Save and report.** Prints the thread count in addition to the sequential fields:
   ```
   openmp 1080x608 K=3 threads=8 time=1.64 ms
   ```

### How the rows are split

- `parallel for` creates a team of threads and divides the iterations of the **outer
  (row) loop** among them.
- `schedule(static)` gives each thread **one contiguous block** of about `height / threads`
  rows, decided once before the loop starts. Every row costs the same amount of work
  (`width × K²` multiplications), so equal blocks already balance the load, and static
  scheduling has no run-time overhead. With 4 threads and 608 rows: thread 0 gets rows
  0–151, thread 1 rows 152–303, and so on. If the rows do not divide evenly, some
  threads get one extra row.
- This holds when all cores run at the same speed. On CPUs with fast and slow cores
  (for example the i7-13620H used for testing), `schedule(dynamic, 16)` or `guided` was
  5–20% faster at 4+ threads, because faster cores take more rows. All schedules, with
  measurements, are compared in [report/openmp_scheduling.md](report/openmp_scheduling.md).
- The outer loop is parallelized, not the inner one: each thread gets a large chunk of
  work, and the threads are created only once instead of once per row.

### Why no locks are needed

- `y` (the loop variable) is private to each thread automatically. `x` is declared inside
  the loop, so it is private too.
- `input`, `kernel` and `output` are **shared**. The input and the kernel are only read.
- Each thread writes only the output pixels of its own rows, so no two threads ever
  write the same memory. There is no race condition, so no `critical`, `atomic` or
  `reduction` is needed.
- Neighbor rows above and below a block are read straight from the shared input image,
  so there are no seams at block edges. In MPI the same rows have to be sent as halo rows.

Because the per-pixel math is still `filterPixel`, the output is **byte-identical** to the
sequential output for every kernel size and thread count.

## 6. MPI implementation (`mpi/main.cpp`)

A **master/worker** design that hands out work **one pixel at a time**. Rank 0 is the
master: it owns the image and does all file I/O. Every other rank is a worker.

```
mpiexec -n <procs> hpf_mpi <input image> <output.png> [kernel_size]
```

Steps:
1. **Start.** `MPI_Init`, then every rank reads its `rank` and the process count `size`.
   Every rank parses the arguments and builds the kernel itself. A bad kernel size prints
   `error: ...` on rank 0, and all ranks exit with code 1.
2. **Load.** Rank 0 loads the image. If that fails it prints `error: cannot load <path>` and
   calls `MPI_Abort`, which stops every rank.
3. **One process (`-n 1`).** There are no workers, so rank 0 runs the sequential double loop
   with `filterPixel` itself.
4. **Two or more processes (timed on rank 0).** For every pixel, row by row:
   - Rank 0 collects the `2K − 1` input values the cross-shaped kernel needs: the pixel
     itself, the `K − 1` pixels above and below it in its column, and the `K − 1` pixels to
     its left and right in its row. Coordinates are clamped into the image (border replication).
   - It sends them to worker `(pixelIndex % (size − 1)) + 1` with `MPI_Send` (round-robin), and
     posts an `MPI_Irecv` for the 1-byte result straight into the output image.
   - After the last pixel of each row it waits for that row's results with `MPI_Waitall`.
5. **Workers** loop on `MPI_Recv(..., MPI_ANY_TAG, ...)`. For a work message they compute
   `sum = 4r × center − (sum of the 2K − 2 neighbors)` and send back `clamp(sum + 128, 0, 255)`.
   An empty message with tag `TAG_DONE` ends the loop; rank 0 sends one to every worker at the end.
6. **Save and report.** Rank 0 saves the image and prints:
   ```
   mpi 1080x608 K=3 procs=4 time=114.096 ms
   ```
7. `MPI_Finalize` on every rank.

### Why the results land in the right place

A worker gets several pixels of a row before rank 0 waits for any of them. MPI's
non-overtaking rule keeps messages between the same two processes, with the same tag, in
the order they were sent. Each worker answers its pixels in the order it received them,
and rank 0 posted the matching `MPI_Irecv`s in that same order. So every result is
written to the right pixel. The output was checked against `hpf_seq` (section 10).

### What the timing shows

- `time=` is measured on rank 0 with `nowMs()`, from just before the first pixel is sent until
  every worker has been told to stop. It includes all communication and excludes image
  load and save. There is no separate scatter/compute/gather breakdown.
- Each pixel costs two messages (2K − 1 bytes out, 1 byte back), while the work per pixel
  is only `2K − 1` additions. The time therefore goes almost entirely into messaging, and with
  2 or more processes the MPI version is **slower than the sequential one** (section 11).
  With `-n 1` it matches the sequential time, because no messages are sent.
- With `n` processes only `n − 1` of them filter: rank 0 only sends and receives.

### Differences from the shared design

- The workers compute the sum themselves instead of calling `filterPixel`. The result is
  the same only because the kernel is the cross shape from `makeHighPassKernel` (`-1` on the
  center row and column, `4r` in the middle). A kernel of another shape would need the worker code changed too.
- The work is split by pixels, not by blocks of rows with halo rows. The row-block design
  is the usual way to cut the message count: one `MPI_Scatterv`/`MPI_Gatherv` per run
  instead of two messages per pixel.

---

## 7. Setup

| Need | For | Notes |
|---|---|---|
| Visual Studio 2026 with "Desktop development with C++" | Compiler (MSVC) and CMake | CMake comes with Visual Studio; it is not on PATH by default. |
| MS-MPI runtime (`msmpisetup.exe`) and SDK (`msmpisdk.msi`) | `hpf_mpi` only | Without them CMake prints a warning and skips `hpf_mpi`. |
| Python 3 with Pillow | Optional: converting formats stb cannot read (for example WebP) | `pip install pillow` |

No other libraries are needed. stb_image is included in `common/`.

## 8. Build

Run from the project folder in PowerShell. CMake is called by its full path because the
Visual Studio copy is not on PATH. In a "Developer PowerShell for VS", plain `cmake` works too.

**Configure** (first time only):
```powershell
& "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" -S . -B build -G "Visual Studio 18 2026" -A x64
```

**Build** (after every code change):
```powershell
& "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe" --build build --config Release --target hpf_seq
```

Use `--target hpf_omp` or `--target hpf_mpi` for the others, or leave `--target` out to
build everything. A target whose `main.cpp` has no `main()` yet fails with `LNK2019: unresolved external symbol main`.

Executables are written to `build\Release\`.

**OpenMP schedule variants.** CMake also builds `hpf_omp_static`, `hpf_omp_dynamic16`,
`hpf_omp_dynamic1` and `hpf_omp_guided`. Each one is a copy of `openmp/main.cpp`, made in
`build\omp_schedules\` by [cmake/omp_schedule.cmake](cmake/omp_schedule.cmake), with only the
`schedule(...)` clause replaced by `static`, `dynamic,16`, `dynamic,1` or `guided`.
`openmp/main.cpp` itself is never changed, and the copies are remade whenever it changes.
They have the same arguments and output as `hpf_omp`, and the GUI uses them to compare schedules
(section 13). Build them with:
```powershell
cmake --build build --config Release --target hpf_omp_static hpf_omp_dynamic16 hpf_omp_dynamic1 hpf_omp_guided
```

**Alternative: MinGW-w64 (MSYS2) instead of Visual Studio.** Install CMake and Ninja
with `pacman -S mingw-w64-x86_64-cmake mingw-w64-x86_64-ninja`, put `C:\msys64\mingw64\bin`
on PATH, then configure once with the Ninja Multi-Config generator (executables still go to `build\Release\`):
```powershell
cmake -S . -B build -G "Ninja Multi-Config"
cmake --build build --config Release --target hpf_omp
```
The programs need the MinGW runtime DLLs (`libgomp-1.dll`, `libstdc++-6.dll`, ...) from
`C:\msys64\mingw64\bin`, so that folder must be on PATH when running them. A PATH entry that
points to a file rather than a folder (for example `...\WindowsApps\python.exe`) makes
Windows stop searching for DLLs, and the program exits with code `0xC0000279` and prints
nothing.

## 9. Run

1. Put the input image in **`data\input\`** (JPG, PNG or BMP).
   WebP is not supported by stb_image. Convert it first:
   ```powershell
   python -c "from PIL import Image; Image.open('data/input/photo.webp').save('data/input/photo.png')"
   ```
2. Run. Give the output a `.png` name in **`data\output\`**:
   ```powershell
   build\Release\hpf_seq.exe data\input\dune.png data\output\seq_k3.png
   ```
   ```powershell
   build\Release\hpf_seq.exe data\input\dune.png data\output\seq_k5.png 5
   ```
   ```powershell
   build\Release\hpf_omp.exe data\input\dune.png data\output\omp_k3.png 3 8
   ```
   ```powershell
   mpiexec -n 4 build\Release\hpf_mpi.exe data\input\dune.png data\output\mpi_k3.png 3
   ```
3. Open the result:
   ```powershell
   start data\output\seq_k3.png
   ```

### Command-line arguments

| Program | Arguments |
|---|---|
| `hpf_seq` | `<input> <output.png> [kernel_size=3]` |
| `hpf_omp` | `<input> <output.png> [kernel_size=3] [threads=all cores]` |
| `hpf_mpi` | `mpiexec -n <procs> hpf_mpi <input> <output.png> [kernel_size=3]` |

The number of threads/processes and the image size are not hard-coded, as the project requires.

## 10. Testing

| Check | Expected |
|---|---|
| Run with a 3×3 kernel | Mostly mid-gray image with light/dark edges, same size as the input |
| Run with `5` | Stronger, thicker edges; longer time than 3×3 |
| Kernel size `4` | `error: kernel size must be odd and >= 3` |
| Missing input file | `error: cannot load <path>` |
| No arguments | Usage line |
| OpenMP output vs sequential output | 0 differing pixels: checked for K = 3, 5, 7 and 1, 2, 3, 4, 7, 8, 16 threads on both test images |
| Thread count `0` | `error: thread count must be >= 1` |
| MPI output vs sequential output | Identical pixels (once implemented) |

## 11. Results

| Image | K | Sequential | OpenMP | MPI |
|---|---|---|---|---|
| dune.png 1080×608 | 3 | 11.4 ms | – | – |

**OpenMP on `dune_large.png` (4320×2432, dune.png upscaled 4×).** Median of 5 runs, filter time only.
Machine: Intel Core i7-13620H (10 cores, 16 logical processors), GCC 16.2 (MinGW-w64), `-O2`.
Speedup = sequential time / OpenMP time.

| K | Sequential | 1 thread | 2 threads | 4 threads | 8 threads | 16 threads |
|---|---|---|---|---|---|---|
| 3 | 82.5 ms | 83.4 ms (0.99×) | 42.7 ms (1.93×) | 24.4 ms (3.38×) | 18.8 ms (4.38×) | 14.8 ms (5.58×) |
| 5 | 188.0 ms | 188.0 ms (1.00×) | 96.3 ms (1.95×) | 59.1 ms (3.18×) | 39.4 ms (4.77×) | 33.6 ms (5.60×) |
| 7 | 337.8 ms | 340.4 ms (0.99×) | 174.0 ms (1.94×) | 103.0 ms (3.28×) | 71.2 ms (4.74×) | 51.2 ms (6.60×) |

- 1 thread ≈ sequential: the OpenMP overhead is negligible.
- 2 threads give almost the ideal 2×.
- Past 4 threads the gain flattens. The i7-13620H has 6 performance cores and 4 slower
  efficiency cores, and 16 logical processors come from hyper-threading, not extra cores.
  With static scheduling, every thread gets the same number of rows, so the slowest core
  decides the finish time. Memory bandwidth also starts to limit K = 3, which does little
  math per byte read.
- Larger kernels scale better (K = 7 reaches 6.6×) because each pixel does more computation per byte of memory read.

Schedule comparison (`static`, `dynamic`, `guided`, `collapse(2)`, `simd`) for 1–16 threads and
K = 3, 5, 7: [report/openmp_scheduling.md](report/openmp_scheduling.md).

For the report, use at least one large image (for example 4000×3000) so the computation
outweighs the overhead, and compare thread/process counts 1, 2, 4 and 8.
Speedup = sequential time / parallel time.

## 12. Third-party code

`common/stb_image.h` (v2.34) and `common/stb_image_write.h` (v1.19) by Sean Barrett,
from <https://github.com/nothings/stb>, public domain. They are used for image file
reading and writing only. All filtering code is our own.

---

## 13. Desktop GUI

A native desktop app (Python + CustomTkinter) that builds the C++ project and runs the
executables, so the whole flow works without the command line. It does no filtering itself:
every result comes from `hpf_seq.exe`, `hpf_omp.exe` or `hpf_mpi.exe`.

### Setup (once)

Python 3.10 or newer, then:

```powershell
python -m pip install -r gui\requirements.txt
```

Visual Studio 2026 with C++ tools must be installed (section 7). The GUI finds the CMake
bundled with Visual Studio by itself; nothing needs to be on PATH.

### Launch

Double-click **`run_app.bat`** in the project folder, or run either of these from the project folder:

```powershell
.\run_app.ps1
```

```powershell
python gui\app.py
```

The window opens maximized.

### Using it

1. **Build Release** (toolbar) configures with
   `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release` and then builds each backend with
   `cmake --build build --config Release --target <hpf_seq|hpf_omp|hpf_mpi>`.
   After `hpf_omp` it also builds the four OpenMP schedule variants (section 8).
   Each target is built separately, so one unfinished backend does not stop the others.
   The dot and text next to the button show the result. **Show log** opens the compiler
   output, and the log opens by itself when a build or run fails.
2. **Image**: **Upload Image…** opens the Windows file dialog (PNG, JPG, BMP). The dropdown
   lists the images already in `data\input\`. The file name and resolution appear below it.
3. **Backend**: Sequential, OpenMP or MPI. A backend is disabled, with the reason shown under
   the control, when:
   - its `main.cpp` has no `main()` yet ("not implemented"),
   - its executable has not been built ("not built"),
   - or, for MPI, MS-MPI is not installed.

   If the source changed after the last build, the backend stays enabled and is marked
   "out of date, rebuild". For OpenMP and MPI, set **Threads** / **Processes** with the
   − / + stepper or by typing a number.

   For OpenMP, **Schedule** picks the loop schedule: `static`, `dynamic, 16`, `dynamic, 1` or
   `guided`. Each choice runs the matching `hpf_omp_<schedule>` executable (section 8).
   The control is disabled for Sequential and MPI. If the variants have not been built yet,
   the note under the backend control says "OpenMP: schedules not built"; click **Build Release**.
   For timing, run each case a few times: a single run can be 10–20% off.
   Medians are in [report/openmp_scheduling.md](report/openmp_scheduling.md).
4. **Kernel**: 3×3 to 11×11. The grid shows the exact weights from `makeHighPassKernel`.
   Cells are shaded in the filter's output tones (0 = mid-gray, −1 darker, the center
   lighter), the same scale as the result image.
5. **Run** runs the selected backend. The output is saved to
   `data\output\<image>_<backend>_k<K>[_n<workers>].png`. For OpenMP the backend part includes
   the schedule, for example `dune_omp_dynamic16_k3_n8.png`.
6. **Viewer**:
   - **Side by side** shows input and output next to each other.
   - **Wipe** shows one image: drag anywhere on it, or use ← / →, to slide the divider
     between input and high-pass output.

   Images are never scaled up. The caption shows the zoom (100% = real pixels).
7. **Runs** (under the viewer) lists every run in the session: image, backend, schedule
   (OpenMP only), kernel, workers, time, and speedup against the latest Sequential run with the same image and
   kernel. Use it for the report's timing comparison.
8. **Status bar**: the last run's time (parsed from the `time=… ms` line the executable
   prints, or `total=… ms` if a version prints that), resolution, backend, kernel and the output path.
   **Save Output…** (toolbar) exports the current result anywhere as PNG, JPG or BMP.

### Troubleshooting

| Message | Fix |
|---|---|
| `Missing GUI packages` from `run_app` | `python -m pip install -r gui\requirements.txt` |
| `CMake not found` | Install Visual Studio with "Desktop development with C++" |
| Backend says "not built" | Click **Build Release** |
| MPI says "MS-MPI not installed" | Install the MS-MPI runtime and SDK, then **Build Release** |
| Run fails with `cannot load` | The image format is not supported (for example WebP); convert to PNG |
