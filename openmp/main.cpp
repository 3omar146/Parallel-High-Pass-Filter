// OpenMP high-pass filter: rows split among threads.
#include <omp.h>

#include <iostream>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

using namespace std;
