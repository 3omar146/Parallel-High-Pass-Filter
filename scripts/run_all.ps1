# Benchmark: runs hpf_seq, hpf_omp and hpf_mpi on one image for several kernel sizes and
# worker counts, and checks each parallel output against the sequential one with compare.py.
#
# usage: .\scripts\run_all.ps1 -Image data\input\<img>.pgm

param(
    [Parameter(Mandatory)] [string] $Image,
    [int[]] $KernelSizes = @(3, 5, 7),
    [int[]] $Workers = @(1, 2, 4, 8),
    [string] $BinDir = "build\Release",
    [string] $OutDir = "data\output"
)

# TODO: for each kernel size: run hpf_seq once as the reference; then for each worker count
# run hpf_omp (threads) and "mpiexec -n" hpf_mpi, and compare each output to the reference.
