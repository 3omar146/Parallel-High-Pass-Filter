#pragma once

#include <string>
#include <vector>

// 8-bit grayscale image, row-major: pixel (x, y) is pixels[y * width + x].
struct Image {
    int width = 0;
    int height = 0;
    std::vector<unsigned char> pixels;
};

// Reads a binary PGM (P5) or PPM (P6, converted to grayscale) with maxval 255.
// Throws std::runtime_error on failure.
Image loadImage(const std::string& path);

// Writes a binary PGM (P5). Throws std::runtime_error on failure.
void saveImage(const std::string& path, const Image& image);
