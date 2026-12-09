// MPI high-pass filter: row blocks with halo rows split among processes.
#include <mpi.h>

#include <iostream>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"

using namespace std;
