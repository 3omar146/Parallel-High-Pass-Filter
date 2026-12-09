// Image struct and PGM image read/write declarations.
#pragma once

#include <string>
#include <vector>

using namespace std;

struct Image {
    int width = 0;
    int height = 0;
    vector<unsigned char> pixels;
};

Image loadImage(const string& path);
void saveImage(const string& path, const Image& image);