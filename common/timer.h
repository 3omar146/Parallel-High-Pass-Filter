// Wall-clock timer for measuring the filter time.
#pragma once

#include <chrono>

using namespace std;

inline double nowMs() {
    return chrono::duration<double, milli>(chrono::steady_clock::now().time_since_epoch()).count();
}