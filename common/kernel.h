// Kernel struct and high-pass kernel builder declaration.
#pragma once

#include <vector>

using namespace std;

struct Kernel {
    int size = 0;
    vector<int> weights;
};

Kernel makeHighPassKernel(int size);