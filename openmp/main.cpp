// OpenMP high-pass filter: rows split among threads.
#include <omp.h>

#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) {
        cout << "usage: hpf_omp <input image> <output.png> [kernel_size] [threads]" << endl;
        return 1;
    }

    try {
        int kernelSize = (argc > 3) ? stoi(argv[3]) : 3;
        if (argc > 4) {
            int threads = stoi(argv[4]);
            if (threads < 1) throw invalid_argument("thread count must be >= 1");
            omp_set_num_threads(threads);
        }

        Kernel kernel = makeHighPassKernel(kernelSize);
        Image input = loadImage(argv[1]);

        Image output;
        output.width = input.width;
        output.height = input.height;
        output.pixels.resize(input.pixels.size());

        double start = nowMs();
        // Each thread gets a contiguous block of rows. The input is only read and every
        // output pixel is written by exactly one thread, so no locking is needed.
        #pragma omp parallel for schedule(static)
        for (int y = 0; y < input.height; y++) {
            for (int x = 0; x < input.width; x++) {
                output.pixels[y * input.width + x] =
                    filterPixel(input.pixels.data(), 0, input.width, input.height, kernel, x, y);
            }
        }
        double elapsed = nowMs() - start;

        saveImage(argv[2], output);
        cout << "openmp " << input.width << "x" << input.height << " K=" << kernelSize
            << " threads=" << omp_get_max_threads() << " time=" << elapsed << " ms" << endl;
    }
    catch (const exception& e) {
        cerr << "error: " << e.what() << endl;
        return 1;
    }
    return 0;
}
