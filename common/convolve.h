#pragma once

#include "kernel.h"

// Added to every filter response so that "no change" maps to mid-gray, as in the
// spec's sample output.
constexpr int kOutputOffset = 128;

// Returns the filtered value of pixel (x, y) in a width x height image.
//
// `src` holds the image rows [srcFirstRow, srcFirstRow + n). For the sequential and
// OpenMP versions that is the whole image (srcFirstRow = 0). For MPI it is the rank's
// block plus its halo rows: it must contain every row in [y - r, y + r] after clamping
// to [0, height - 1], where r = kernel.radius().
//
// Borders replicate the edge pixel. The result is clamp(sum + kOutputOffset, 0, 255).
inline unsigned char filterPixel(const unsigned char* src, int srcFirstRow, int width, int height,
                                 const Kernel& kernel, int x, int y) {
    // TODO: sum kernel weight * neighbor pixel over the K x K window,
    // clamping neighbor coordinates into the image.
    (void)src, (void)srcFirstRow, (void)width, (void)height, (void)kernel, (void)x, (void)y;
    return 0;
}
