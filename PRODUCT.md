# Product

<!-- impeccable:product-schema 1 -->

## Platform

desktop (Windows; Python + CustomTkinter app that drives the C++ build and executables)

## Stack

C++17 filter executables built with CMake + MSVC (Visual Studio 18). Desktop GUI in Python 3 with CustomTkinter and Pillow, launched with `python gui/app.py`. No web server, no browser.

## Users

The student team building HPC Project #2 (Parallel High-Pass Filter), on Windows laptops while developing, and the course evaluators watching a live demo at the project discussion (possibly on a projector, so text and timings must read at a distance).

## Product Purpose

Build and run the three filter implementations (Sequential, OpenMP, MPI) without the command line: pick an image, a kernel size, a backend and a worker count, run, compare input and high-pass output, and compare run times across backends. Success: a run and its timing take one click, and the speed difference between backends is visible at a glance.

## Operating Context

- Executables: `build\Release\hpf_seq.exe`, `hpf_omp.exe`, `hpf_mpi.exe` (MPI via `mpiexec -n`). CLI `<input> <output.png> [kernel_size] [threads]`; each prints a line with `time=<ms> ms`.
- Images in `data/input/` (JPG/PNG/BMP); results in `data/output/` (git-ignored).
- OpenMP and MPI may be stubs (no `main`) during development; MPI needs MS-MPI installed.
- Report deliverable needs input/output screenshots and a time comparison across approaches.

## Capabilities and Constraints

- Kernel: odd K >= 3, cross-shaped, weights sum to 0 (`common/kernel.cpp`).
- Thread/process count and image size must be dynamic (course requirement).
- The GUI must not reimplement the filter; all filtering runs in the C++ executables.
- Course rule: AI-generated code without authorization counts as cheating; the filter code is written by the team.

## Evidence on Hand

- Sample image: `data/input/dune.png` (1080×608).
- Measured: sequential, K=3, 11.4 ms on that image.
- No OpenMP/MPI timings exist yet; never invent them.

## Product Principles

1. The C++ executables are the source of truth; the GUI only builds, runs and shows.
2. Image fidelity first: nothing in the interface may bias how edges and gray levels are judged.
3. Timing is the headline result; every run's numbers stay comparable.
4. Unbuilt or unimplemented backends are visible but cannot be run.

## Accessibility & Inclusion

Readable at projector distance: body text at least 14 px equivalent, numbers in tabular figures, text contrast >= 4.5:1.
