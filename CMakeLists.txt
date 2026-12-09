cmake_minimum_required(VERSION 3.20)
project(ParallelHighPassFilter LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_library(hpf_common STATIC common/image_io.cpp common/kernel.cpp)
target_include_directories(hpf_common PUBLIC common)

add_executable(hpf_seq sequential/main.cpp)
target_link_libraries(hpf_seq PRIVATE hpf_common)

# MSVC's default /openmp is OpenMP 2.0; the LLVM runtime adds 3.0+ features such as collapse.
if(MSVC)
  set(OpenMP_RUNTIME_MSVC llvm)
endif()
find_package(OpenMP REQUIRED COMPONENTS CXX)
add_executable(hpf_omp openmp/main.cpp)
target_link_libraries(hpf_omp PRIVATE hpf_common OpenMP::OpenMP_CXX)

find_package(MPI COMPONENTS CXX)
if(MPI_CXX_FOUND)
  add_executable(hpf_mpi mpi/main.cpp)
  target_link_libraries(hpf_mpi PRIVATE hpf_common MPI::MPI_CXX)
else()
  message(WARNING "MPI not found: skipping hpf_mpi. On Windows install the MS-MPI runtime and SDK.")
endif()
