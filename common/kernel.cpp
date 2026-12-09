#include "kernel.h"

#include <stdexcept>

Kernel makeHighPassKernel(int size) {
    // TODO: reject even sizes and sizes below 3 (std::invalid_argument).
    // Fill a size x size grid: -1 on the center row and center column,
    // 4 * radius at the center, 0 elsewhere.
    (void)size;
    throw std::logic_error("makeHighPassKernel not implemented");
}
