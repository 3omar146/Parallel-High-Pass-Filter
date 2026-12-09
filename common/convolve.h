// Computes the filtered value of one pixel with the kernel.
#pragma once

#include <algorithm>

#include "kernel.h"

using namespace std;

inline unsigned char filterPixel(const unsigned char* src, int firstRow, int width, int height,
    const Kernel& kernel, int x, int y) {
    int r = kernel.size / 2;
    int sum = 0;
    for (int ky = -r; ky <= r; ky++) {
        for (int kx = -r; kx <= r; kx++) {
            int px = clamp(x + kx, 0, width - 1);
            int py = clamp(y + ky, 0, height - 1);
            int weight = kernel.weights[(ky + r) * kernel.size + (kx + r)];
            sum += weight * src[(py - firstRow) * width + px];
        }
    }
    return (unsigned char)clamp(sum + 128, 0, 255);
}