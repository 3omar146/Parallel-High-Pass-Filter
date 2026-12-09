// Reads and writes grayscale PGM images.
#include "image_io.h"

#include <fstream>
#include <stdexcept>

using namespace std;

Image loadImage(const string& path) {
    ifstream file(path, ios::binary);
    if (!file) throw runtime_error("cannot open " + path);

    Image image;
    string format;
    int maxValue;
    file >> format >> image.width >> image.height >> maxValue;
    file.get();

    if (format != "P5" || maxValue != 255) throw runtime_error(path + " is not an 8-bit P5 PGM");

    image.pixels.resize(image.width * image.height);
    file.read((char*)image.pixels.data(), image.pixels.size());
    return image;
}

void saveImage(const string& path, const Image& image) {
    ofstream file(path, ios::binary);
    file << "P5\n" << image.width << " " << image.height << "\n255\n";
    file.write((const char*)image.pixels.data(), image.pixels.size());
}