// Builds the K x K high-pass kernel.
#include "kernel.h"

#include <stdexcept>

using namespace std;

Kernel makeHighPassKernel(int size) {
    if (size < 3 || size % 2 == 0) throw invalid_argument("kernel size must be odd and >= 3");

    Kernel kernel;
    kernel.size = size;
    kernel.weights.assign(size * size, 0);

    int center = size / 2;
    for (int i = 0; i < size; i++) {
        kernel.weights[center * size + i] = -1;
        kernel.weights[i * size + center] = -1;
    }
    kernel.weights[center * size + center] = 4 * center;
    return kernel;
}