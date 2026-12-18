#include <mpi.h>
#include <algorithm>
#include <exception>
#include <iostream>
#include <string>
#include <vector>

#include "convolve.h"
#include "image_io.h"
#include "kernel.h"
#include "timer.h"

using namespace std;

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    if (argc < 3) {
        if (rank == 0) cerr << "Usage: hpf_mpi <input> <output> [kernel_size]\n";
        MPI_Finalize();
        return 1;
    }

    int kernelSize;
    Kernel kernel;
    try {
        kernelSize = (argc > 3) ? stoi(argv[3]) : 3;
        kernel = makeHighPassKernel(kernelSize);
    }
    catch (const exception& e) {
        if (rank == 0) cerr << "error: " << e.what() << endl;
        MPI_Finalize();
        return 1;
    }
    int radius = kernelSize / 2;
    int neededCount = 2 * kernelSize - 1;

    const int TAG_WORK = 0;
    const int TAG_DONE = 1;

    if (rank == 0) {
        Image input;
        try {
            input = loadImage(argv[1]);
        }
        catch (const exception& e) {
            cerr << "error: " << e.what() << endl;
            MPI_Abort(MPI_COMM_WORLD, 1);
        }
        int width = input.width;
        int height = input.height;
        int totalPixels = width * height;

        Image output;
        output.width = width;
        output.height = height;
        output.pixels.resize(totalPixels);

        double start = nowMs();
        int numWorkers = size - 1;

        if (numWorkers == 0) {
            for (int i = 0; i < height; i++) {
                for (int j = 0; j < width; j++) {
                    output.pixels[i * width + j] =
                        filterPixel(input.pixels.data(), 0, width, height, kernel, j, i);
                }
            }
        }
        else {
            vector<unsigned char> needed;
            needed.reserve(neededCount);
            vector<MPI_Request> reqs(width);

            for (int i = 0; i < height; i++) {
                for (int j = 0; j < width; j++) {
                    needed.clear();

                    needed.push_back(input.pixels[i * width + j]);

                    for (int di = -radius; di <= radius; di++) {
                        if (di == 0) continue;
                        int ni = clamp(i + di, 0, height - 1);
                        needed.push_back(input.pixels[ni * width + j]);
                    }

                    for (int dj = -radius; dj <= radius; dj++) {
                        if (dj == 0) continue;
                        int nj = clamp(j + dj, 0, width - 1);
                        needed.push_back(input.pixels[i * width + nj]);
                    }

                    int pixelIdx = i * width + j;
                    int worker = (pixelIdx % numWorkers) + 1;

                    MPI_Send(needed.data(), neededCount, MPI_UNSIGNED_CHAR,
                        worker, TAG_WORK, MPI_COMM_WORLD);
                    MPI_Irecv(&output.pixels[pixelIdx], 1, MPI_UNSIGNED_CHAR,
                        worker, TAG_WORK, MPI_COMM_WORLD, &reqs[j]);
                }
                MPI_Waitall(width, reqs.data(), MPI_STATUSES_IGNORE);
            }
        }

        for (int worker = 1; worker <= numWorkers; worker++) {
            MPI_Send(nullptr, 0, MPI_UNSIGNED_CHAR, worker, TAG_DONE, MPI_COMM_WORLD);
        }

        double elapsed = nowMs() - start;

        try {
            saveImage(argv[2], output);
        }
        catch (const exception& e) {
            cerr << "error: " << e.what() << endl;
            MPI_Abort(MPI_COMM_WORLD, 1);
        }
        cout << "mpi " << width << "x" << height << " K=" << kernelSize
            << " procs=" << size << " time=" << elapsed << " ms" << endl;
    }
    else {
        vector<unsigned char> needed(neededCount);
        MPI_Status status;

        while (true) {
            MPI_Recv(needed.data(), neededCount, MPI_UNSIGNED_CHAR,
                0, MPI_ANY_TAG, MPI_COMM_WORLD, &status);

            if (status.MPI_TAG == TAG_DONE) break;

            int sum = (4 * radius) * needed[0];
            for (int i = 1; i < neededCount; i++) {
                sum -= needed[i];
            }

            unsigned char result = (unsigned char)clamp(sum + 128, 0, 255);
            MPI_Send(&result, 1, MPI_UNSIGNED_CHAR, 0, TAG_WORK, MPI_COMM_WORLD);
        }
    }

    MPI_Finalize();
    return 0;
}