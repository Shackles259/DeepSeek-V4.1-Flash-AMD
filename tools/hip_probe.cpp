// SPDX-License-Identifier: MIT
// Read the actual HIP ordinals. A small BLAS smoke test runs only with --gemm.
#include <hip/hip_runtime.h>
#include <hipblas/hipblas.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <string>

#define HIP_OK(op) do { hipError_t rc = (op); if (rc != hipSuccess) { \
  std::fprintf(stderr, "%s: %s\n", #op, hipGetErrorString(rc)); return 1; } } while (0)
#define BLAS_OK(op) do { hipblasStatus_t rc = (op); if (rc != HIPBLAS_STATUS_SUCCESS) { \
  std::fprintf(stderr, "%s: hipBLAS status %d\n", #op, int(rc)); return 1; } } while (0)

static int gemm(int ordinal) {
    HIP_OK(hipSetDevice(ordinal));
    hipDeviceProp_t p{};
    HIP_OK(hipGetDeviceProperties(&p, ordinal));
    std::string arch(p.gcnArchName);
    arch = arch.substr(0, arch.find(':'));
    const char* target = std::getenv("GPU_ARCH");
    if (target && *target && arch != target) {
        std::fprintf(stderr, "GPU_ARCH=%s but HIP device %d reports %s. Check visibility and ordinal.\n",
                     target, ordinal, arch.c_str());
        return 2;
    }
    size_t free_bytes = 0, total_bytes = 0;
    HIP_OK(hipMemGetInfo(&free_bytes, &total_bytes));
    std::printf("HIP %d  %s  %.1f MiB free before GEMM\n", ordinal, arch.c_str(), free_bytes / 1048576.0);
    if (arch == "gfx906") {
        std::puts("Check that the loaded rocBLAS provides gfx906 kernels, even if the HIP build succeeded.");
    }
    std::fflush(stdout);
    constexpr int n = 128;
    constexpr size_t bytes = n * n * sizeof(float);
    std::vector<float> buf(n * n, 1.0f);
    struct Buffers {
        float* device = nullptr;
        hipblasHandle_t blas = nullptr;
        ~Buffers() {
            if (device) (void)hipFree(device);
            if (blas) (void)hipblasDestroy(blas);
        }
    } resources;
    auto& dev = resources.device;
    auto& handle = resources.blas;
    BLAS_OK(hipblasCreate(&handle));
    HIP_OK(hipMalloc(reinterpret_cast<void**>(&dev), 3 * bytes));
    HIP_OK(hipMemcpy(dev, buf.data(), bytes, hipMemcpyHostToDevice));
    HIP_OK(hipMemcpy(dev+n*n, buf.data(), bytes, hipMemcpyHostToDevice));
    HIP_OK(hipMemset(dev+2*n*n, 0, bytes));
    const float a = 1, b = 0;
    BLAS_OK(hipblasSgemm(handle, HIPBLAS_OP_N, HIPBLAS_OP_N, n, n, n,
                         &a, dev, n, dev+n*n, n, &b, dev+2*n*n, n));
    HIP_OK(hipDeviceSynchronize());
    HIP_OK(hipMemcpy(buf.data(), dev+2*n*n, bytes, hipMemcpyDeviceToHost));
    HIP_OK(hipFree(dev));
    dev = nullptr;
    BLAS_OK(hipblasDestroy(handle));
    handle = nullptr;
    for (float v : buf) if (v != float(n)) {
        std::fprintf(stderr, "Unexpected GEMM result %g\n", double(v));
        return 1;
    }
    std::puts("SGEMM 128x128 OK (FP32 smoke test only)");
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 1 && (argc != 3 || std::strcmp(argv[1], "--gemm"))) {
        std::fprintf(stderr, "Usage: hip-probe [--gemm HIP_ORDINAL]\n");
        return 2;
    }
    int count = 0;
    HIP_OK(hipGetDeviceCount(&count));
    if (!count) { std::fprintf(stderr, "No visible HIP device\n"); return 1; }
    for (int i = 0; i < count; ++i) {
        hipDeviceProp_t p{};
        HIP_OK(hipGetDeviceProperties(&p, i));
        char pci[64]{};
        HIP_OK(hipDeviceGetPCIBusId(pci, sizeof(pci), i));
        std::printf("HIP %d  %s  %s  %s  wave%d  %.2f GiB total\n",
                    i, pci, p.name, p.gcnArchName, p.warpSize, p.totalGlobalMem / 1073741824.0);
    }
    if (argc == 1) return 0;
    char* end = nullptr;
    long ordinal = std::strtol(argv[2], &end, 10);
    if (end == argv[2] || *end || ordinal < 0 || ordinal >= count) {
        std::fprintf(stderr, "Invalid HIP ordinal\n");
        return 2;
    }
    return gemm(int(ordinal));
}
