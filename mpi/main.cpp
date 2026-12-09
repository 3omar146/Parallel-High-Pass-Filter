// MPI high-pass filter: row blocks with halo rows, one block per process.
// Usage: mpiexec -n <procs> hpf_mpi <input.pgm> <output.pgm> [kernel_size=3]
// Plan: CLAUDE.md, "3. MPI".

#include <mpi.h>

#include <cstdio>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);
    int rank = 0;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);

    // TODO:
    //   1. Check args; build the kernel on every rank; rank 0 loads the image.
    //   2. MPI_Bcast {width, height}.
    //   3. Partition rows and add K/2 halo rows; MPI_Scatterv the blocks.
    //   4. Filter the owned rows with filterPixel(localIn, haloFirstRow, w, h, kernel, x, y).
    //   5. MPI_Gatherv the owned rows to rank 0, which saves the output.
    //   6. Time scatter / compute / gather / total with MPI_Wtime; rank 0 prints them.
    if (rank == 0) std::fprintf(stderr, "hpf_mpi: not implemented yet\n");

    MPI_Finalize();
    return 2;
}
