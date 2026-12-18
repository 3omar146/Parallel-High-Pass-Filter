# Writes a copy of openmp/main.cpp whose schedule(...) clause is replaced by schedule(${SCHEDULE}).
# Run as: cmake -DIN=<main.cpp> -DOUT=<copy.cpp> -DSCHEDULE=<clause> -P omp_schedule.cmake
# openmp/main.cpp itself is never modified.

file(READ "${IN}" source)
string(REGEX MATCHALL "schedule\\([^)]*\\)" clauses "${source}")
list(LENGTH clauses count)
if(NOT count EQUAL 1)
  message(FATAL_ERROR "${IN} must contain exactly one schedule(...) clause, found ${count}")
endif()
string(REGEX REPLACE "schedule\\([^)]*\\)" "schedule(${SCHEDULE})" source "${source}")

# #line makes compiler messages point at openmp/main.cpp, not at this copy.
file(WRITE "${OUT}" "#line 1 \"${IN}\"\n${source}")
