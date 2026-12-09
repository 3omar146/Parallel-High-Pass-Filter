// Sequential high-pass filter: the baseline time and the reference output.
// Usage: hpf_seq <input.pgm> <output.pgm> [kernel_size=3]
// Plan: CLAUDE.md, "1. Sequential".

#include <cstdio>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

int main(int argc, char** argv) {
    if (argc < 3) {
        std::fprintf(stderr, "usage: %s <input.pgm> <output.pgm> [kernel_size=3]\n", argv[0]);
        return 1;
    }

    // TODO:
    //   1. Build the kernel (argv[3], default 3) and load the input image.
    //   2. Allocate an output image of the same size.
    //   3. Time a loop over every (x, y) that calls filterPixel(input, 0, w, h, kernel, x, y).
    //   4. Save the output and print "sequential WxH K=.. time=.. ms".
    std::fprintf(stderr, "hpf_seq: not implemented yet\n");
    return 2;
}
