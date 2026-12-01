# GPU stack trên máy đo S1

| Tầng | Cấu hình đã xác minh |
|---|---|
| Phần cứng | NVIDIA GeForce RTX 4060 Laptop GPU, 8.188 MiB VRAM, compute capability 8.9 (`sm_89`) |
| Hệ điều hành và driver | Windows 11 Home build 26300, NVIDIA 621.40 |
| Runtime và thư viện GPU | CUDA 13.0 trong wheel PyTorch, cuDNN 9.24.0 (`92400`) |
| Python và framework | Python 3.11.18, PyTorch `2.14.1+cu130`, torchvision `0.29.1+cu130` |
| Workload | ResNet-18 của S1, ảnh CIFAR-10 được phóng lên 64 × 64 |

```text
RTX 4060 Laptop (sm_89)
  → Driver NVIDIA 621.40
  → CUDA runtime 13.0 và cuDNN 9.24.0
  → PyTorch 2.14.1 + torchvision 0.29.1
  → Pipeline ResNet-18 của S1
```

PyTorch nhận GPU và benchmark ghi `valid: true`. `nvidia-smi` báo CUDA UMD 13.5 theo driver. Phiên bản runtime mà PyTorch dùng là 13.0, đọc từ `torch.version.cuda`. Trường `os` trong `env.json` ghi `Windows 10` theo nhận diện của Python. Tên hệ điều hành và build trong bảng lấy từ `Win32_OperatingSystem`. [Kết quả môi trường](../../results/env.json) · [Benchmark baseline](../../results/s1/bench_baseline.json)

## Wheel CUDA yêu cầu driver mới hơn

Nếu driver quá cũ để khởi tạo CUDA runtime, có thể gặp `cudaErrorInsufficientDriver`. Nếu runtime khởi tạo được nhưng một tính năng cần driver mới hơn, lời gọi có thể trả `cudaErrorCallRequiresNewerDriver`. Tầng cần kiểm tra là giao diện giữa CUDA runtime đi cùng wheel và driver NVIDIA trên máy. Đối chiếu `torch.version.cuda` với phiên bản driver và bảng tương thích của NVIDIA. [Tương thích CUDA](https://docs.nvidia.com/deploy/cuda-compatibility/latest/minor-version-compatibility.html) · [Mã lỗi CUDA Runtime](https://docs.nvidia.com/cuda/cuda-runtime-api/cuda_runtime_api/group__CUDART__TYPES.html)

## Image chỉ có mã GPU `sm_90`

Mã GPU biên dịch cho `sm_90` không tương thích với RTX 4060 Laptop `sm_89`. Nếu image chỉ có mã đó, driver có thể báo lỗi `no kernel image is available for execution on the device`. Image cần chứa cubin tương thích với Ada, chẳng hạn `sm_89`, hoặc PTX có đích tương thích để driver biên dịch khi chạy. [Hướng dẫn tương thích NVIDIA Ada](https://docs.nvidia.com/cuda/ada-compatibility-guide/index.html)
