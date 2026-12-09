// Reads images (JPG, PNG, BMP, ...) as grayscale and writes PNG, using stb_image.
#define _CRT_SECURE_NO_WARNINGS
#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "image_io.h"

#include <stdexcept>

#include "stb_image.h"
#include "stb_image_write.h"

using namespace std;

Image loadImage(const string& path) {
    Image image;
    int channels;
    unsigned char* data = stbi_load(path.c_str(), &image.width, &image.height, &channels, 1);
    if (!data) throw runtime_error("cannot load " + path);

    image.pixels.assign(data, data + image.width * image.height);
    stbi_image_free(data);
    return image;
}

void saveImage(const string& path, const Image& image) {
    if (!stbi_write_png(path.c_str(), image.width, image.height, 1, image.pixels.data(), image.width))
        throw runtime_error("cannot save " + path);
}