#pragma once

#include <vector>

// Square convolution kernel, row-major: weight (kx, ky) is weights[ky * size + kx].
struct Kernel {
    int size = 0;
    std::vector<int> weights;

    int radius() const { return size / 2; }
};

// Builds a high-pass kernel of odd size >= 3: -1 along the center row and the center
// column, 4 * radius at the center, 0 elsewhere. Size 3 gives the spec kernel
//   0 -1  0
//  -1  4 -1
//   0 -1  0
// Throws std::invalid_argument for an even size or a size below 3.
Kernel makeHighPassKernel(int size);
