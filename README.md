# Parallel High-Pass Filter

HPC Project #2: sharpen an image with the high-pass kernel

```
 0 -1  0
-1  4 -1
 0 -1  0
```

in three implementations: Sequential, OpenMP and MPI. Bonus: any odd kernel size.

## Layout

```
common/       shared code: image I/O (PGM), kernel builder, filterPixel, timer
sequential/   hpf_seq
openmp/       hpf_omp
mpi/          hpf_mpi (built only if MPI is found)
scripts/      convert.py, compare.py, run_all.ps1
data/input/   test images
data/output/  results (git-ignored)
report/       report and screenshots
```

## Build

Requires Visual Studio 2026 (MSVC + CMake). MPI needs the MS-MPI runtime and SDK.

```powershell
cmake -S . -B build -G "Visual Studio 18 2026" -A x64
cmake --build build --config Release
```

## Run

```powershell
build\Release\hpf_seq.exe <input.pgm> <output.pgm> [kernel_size]
build\Release\hpf_omp.exe <input.pgm> <output.pgm> [kernel_size] [threads]
mpiexec -n <procs> build\Release\hpf_mpi.exe <input.pgm> <output.pgm> [kernel_size]
```

The implementation plan and design decisions are in [CLAUDE.md](CLAUDE.md).
