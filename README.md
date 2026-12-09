# Parallel High-Pass Filter

High Performance Computing course project #2. The program sharpens an image with a
high-pass convolution filter. It is written three ways, so their run times can be compared:

| Implementation | Executable | Status |
|---|---|---|
| Sequential | `hpf_seq` | Done |
| OpenMP (shared-memory threads) | `hpf_omp` | Not started |
| MPI (distributed processes) | `hpf_mpi` | Not started |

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
├── CMakeLists.txt          Build: hpf_common library + hpf_seq, hpf_omp, hpf_mpi
├── README.md               This file
├── CLAUDE.md               Implementation plans and design decisions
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
│   ├── compare.py          Compare two output images pixel by pixel (to be written)
│   └── run_all.ps1         Benchmark all versions (to be written)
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
- **MPI:** each process holds only its block of rows plus a few extra rows above and
  below (halo rows), so `firstRow` is the global index of the first row it holds.
  `y` stays a global row number, and the function subtracts `firstRow` to find the row in
  the local buffer. That keeps the borders identical to the sequential version.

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

_Not implemented yet. This section will be filled in when the OpenMP version is done._

## 6. MPI implementation (`mpi/main.cpp`)

_Not implemented yet. This section will be filled in when the MPI version is done._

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
3. Open the result:
   ```powershell
   start data\output\seq_k3.png
   ```

### Command-line arguments

| Program | Arguments |
|---|---|
| `hpf_seq` | `<input> <output.png> [kernel_size=3]` |
| `hpf_omp` | `<input> <output.png> [kernel_size=3] [threads]` (planned) |
| `hpf_mpi` | `mpiexec -n <procs> hpf_mpi <input> <output.png> [kernel_size=3]` (planned) |

The number of threads/processes and the image size are not hard-coded, as the project requires.

## 10. Testing

| Check | Expected |
|---|---|
| Run with a 3×3 kernel | Mostly mid-gray image with light/dark edges, same size as the input |
| Run with `5` | Stronger, thicker edges; longer time than 3×3 |
| Kernel size `4` | `error: kernel size must be odd and >= 3` |
| Missing input file | `error: cannot load <path>` |
| No arguments | Usage line |
| OpenMP / MPI output vs sequential output | Identical pixels (once implemented) |

## 11. Results

| Image | K | Sequential | OpenMP | MPI |
|---|---|---|---|---|
| dune.png 1080×608 | 3 | 11.4 ms | – | – |

For the report, use at least one large image (for example 4000×3000) so the computation
outweighs the overhead, and compare thread/process counts 1, 2, 4 and 8.
Speedup = sequential time / parallel time.

## 12. Third-party code

`common/stb_image.h` (v2.34) and `common/stb_image_write.h` (v1.19) by Sean Barrett,
from <https://github.com/nothings/stb>, public domain. They are used for image file
reading and writing only. All filtering code is our own.
