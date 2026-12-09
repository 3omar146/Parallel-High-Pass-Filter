#include "image_io.h"

#include <stdexcept>

Image loadImage(const std::string& path) {
    // TODO: open in binary mode, read the header "P5|P6 <width> <height> <maxval>"
    // (skip '#' comments), require maxval 255, read the pixel bytes,
    // and convert P6 RGB to gray with (299R + 587G + 114B) / 1000.
    throw std::runtime_error("loadImage not implemented: " + path);
}

void saveImage(const std::string& path, const Image& image) {
    // TODO: write the header "P5\n<width> <height>\n255\n", then the pixel bytes.
    (void)image;
    throw std::runtime_error("saveImage not implemented: " + path);
}
