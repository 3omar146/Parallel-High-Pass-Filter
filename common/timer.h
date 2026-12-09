#pragma once

// Wall-clock stopwatch. Starts when constructed.
class Timer {
public:
    // TODO: record the start time (std::chrono::steady_clock).
    void restart() {}

    // TODO: return milliseconds since construction or the last restart().
    double elapsedMs() const { return 0.0; }
};
