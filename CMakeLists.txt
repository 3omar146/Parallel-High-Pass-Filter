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

if(MSVC)
  set(OpenMP_RUNTIME_MSVC llvm)
endif()
find_package(OpenMP REQUIRED COMPONENTS CXX)
add_executable(hpf_omp openmp/main.cpp)
target_link_libraries(hpf_omp PRIVATE hpf_common OpenMP::OpenMP_CXX)

# Schedule variants for the GUI: hpf_omp_<name> is openmp/main.cpp with only its schedule(...)
# clause replaced. The copies are generated in the build folder; openmp/main.cpp is not changed.
foreach(variant IN ITEMS "static|static" "dynamic16|dynamic,16" "dynamic1|dynamic,1" "guided|guided")
  string(REPLACE "|" ";" parts "${variant}")
  list(GET parts 0 name)
  list(GET parts 1 clause)
  set(copy "${CMAKE_CURRENT_BINARY_DIR}/omp_schedules/hpf_omp_${name}.cpp")
  add_custom_command(
    OUTPUT "${copy}"
    COMMAND "${CMAKE_COMMAND}" "-DIN=${CMAKE_CURRENT_SOURCE_DIR}/openmp/main.cpp" "-DOUT=${copy}"
            "-DSCHEDULE=${clause}" -P "${CMAKE_CURRENT_SOURCE_DIR}/cmake/omp_schedule.cmake"
    DEPENDS openmp/main.cpp cmake/omp_schedule.cmake
    COMMENT "hpf_omp_${name}: openmp/main.cpp with schedule(${clause})"
  )
  add_executable(hpf_omp_${name} "${copy}")
  target_link_libraries(hpf_omp_${name} PRIVATE hpf_common OpenMP::OpenMP_CXX)
endforeach()

find_package(MPI COMPONENTS CXX)
if(MPI_CXX_FOUND)
  add_executable(hpf_mpi mpi/main.cpp)
  target_link_libraries(hpf_mpi PRIVATE hpf_common MPI::MPI_CXX)
else()
  message(WARNING "MPI not found: skipping hpf_mpi. On Windows install the MS-MPI runtime and SDK.")
endif()
