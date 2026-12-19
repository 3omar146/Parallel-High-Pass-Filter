// Sequential high-pass filter.
#include <exception>
#include <iostream>
#include <string>
#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) {
        cout << "usage: hpf_seq <input image> <output.png> [kernel_size]" << endl;
        return 1;
    }

    try {
        int kernelSize = (argc > 3) ? stoi(argv[3]) : 3;
        Kernel kernel = makeHighPassKernel(kernelSize);
        Image input = loadImage(argv[1]);

        Image output;
        output.width = input.width;
        output.height = input.height;
        output.pixels.resize(input.pixels.size());

        double start = nowMs();
        for (int y = 0; y < input.height; y++) {
            for (int x = 0; x < input.width; x++) {
                output.pixels[y * input.width + x] =
                    filterPixel(input.pixels.data(), 0, input.width, input.height, kernel, x, y);
            }
        }
        double elapsed = nowMs() - start;

        saveImage(argv[2], output);
        cout << "sequential " << input.width << "x" << input.height << " K=" << kernelSize
            << " time=" << elapsed << " ms" << endl;
    }
    catch (const exception& e) {
        cerr << "error: " << e.what() << endl;
        return 1;
    }
    return 0;
}