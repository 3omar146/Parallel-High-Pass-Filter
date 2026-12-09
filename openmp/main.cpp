// OpenMP high-pass filter: rows split among threads in one shared-memory process.
// Usage: hpf_omp <input.pgm> <output.pgm> [kernel_size=3] [threads]
// Plan: CLAUDE.md, "2. OpenMP".

#include <omp.h>

#include <cstdio>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

int main(int argc, char** argv) {
    if (argc < 3) {
        std::fprintf(stderr, "usage: %s <input.pgm> <output.pgm> [kernel_size=3] [threads]\n", argv[0]);
        return 1;
    }

    // TODO:
    //   1. Build the kernel (argv[3], default 3); set the thread count from argv[4] if given.
    //   2. Load the input image and allocate the output.
    //   3. Time the row loop parallelized with "#pragma omp parallel for", calling filterPixel.
    //   4. Save the output and print "openmp WxH K=.. threads=.. time=.. ms".
    std::fprintf(stderr, "hpf_omp: not implemented yet\n");
    return 2;
}
