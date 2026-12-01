# Báo cáo cá nhân · Lab 17

## 1. Thông tin học viên

- Họ và tên: Mai Xuân Khang
- MSSV: 2A202603722
- Lớp: L3B - Track 2
- Email: 26ai.khangmx@vinuni.edu.vn
- Link repo bài nộp: [Repo GitHub](https://github.com/KhangMai123/K5-L3L4-Track2-DAY17-MaiXuanKhang-2A202603722-GPU-Platform)
- Ngày học Day17 theo lịch lớp: 1/12/2026.
- Môi trường S1 và laptop S2: Windows 11, Python 3.11.18, RTX 4060 Laptop. [GPU](../../results/env.json) · [Máy local](../../results/local.json)
- Nguồn S1: benchmark GPU local trên RTX 4060 Laptop. [Export S1](../../results/s1.json)

## 2. Tóm tắt cách làm

Bài lab thực hiện khảo sát hiệu năng GPU, tối ưu pipeline huấn luyện và suy luận, đánh giá các phương pháp xử lý song song trên CPU, sau đó áp dụng kết quả vào bài toán thiết kế hệ thống AI có khả năng mở rộng.

Quá trình thực hiện gồm đo baseline, xác định nút thắt bằng profiling, thử nghiệm BF16 và thay đổi batch size. Phần S2 so sánh threads, processes và async, kiểm tra sharding và hai cơ chế autoscaling. Phần S3 áp dụng các kết quả để xây dựng kiến trúc LogiX-VN.

Bằng chứng hiện có cho thấy S1 và S2 đã có kết quả đo và export. S3 có thiết kế và hai manifest kiểm tra offline. `run.py s3 check` đạt **19/19** mục.

## 3. Kết quả và bằng chứng

### S1 — GPU

| Chỉ số | Kết quả |
| --- | ---: |
| Train throughput baseline | 982,7 ảnh/s |
| Train throughput tốt nhất | 1.132,4 ảnh/s |
| Inference throughput baseline | 3.191,3 ảnh/s |
| Inference throughput tốt nhất | 5.080,4 ảnh/s |
| Tăng tốc inference | 1,59× |
| Agreement | 100% |

Các lượt đo gồm baseline, train-bf16, infer-batch64 và train-defer-loss.

Cấu hình được export là infer-batch64. Thử nghiệm train-defer-loss không mang lại cải thiện hiệu năng, thể hiện qua việc throughput train giảm 17,2% so với lượt trước.

Bằng chứng chính nằm trong [STACK.md](../../submission/s1/STACK.md), [OPTIMISE.md](../../submission/s1/OPTIMISE.md), [export S1](../../results/s1.json) và các file benchmark tương ứng.

- `infer-batch64` · **5.080,4 ảnh/s**, P95 batch **4,01 ms** và cold start **0,197 s**.
- [Profile baseline](../../results/s1/profile_baseline_summary.json) · [baseline](../../results/s1/bench_baseline.json) · [train-bf16](../../results/s1/bench_train-bf16.json) · [infer-batch64](../../results/s1/bench_infer-batch64.json) · [train-defer-loss](../../results/s1/bench_train-defer-loss.json)

### S2 — Cụm worker

Dự đoán được lưu tại commit a886f1d trước khi chạy matrix. Kết quả matrix hoàn thành 12/12 ô.

Threads phù hợp với workload SHA-256 và I/O, trong khi processes mang lại cải thiện rõ rệt cho workload Python thuần.

Kết quả sharding xử lý 6.000/6.000 kiện, không mất và không trùng dữ liệu, độ lệch tải đạt 1,031×.

Queue policy giảm P95 thời gian chờ từ 200 giây xuống còn 1 giây và không vi phạm SLO trong mô phỏng.

Bằng chứng nằm trong [predictions.yaml](../../submission/s2/predictions.yaml), [FINDINGS.md](../../submission/s2/FINDINGS.md), [export S2](../../results/s2.json) và các file kết quả thành phần.

- Matrix **12/12 ô**. Shard **6.000 kiện đúng một lần**. P95 chờ **200 s** với CPU và **1 s** với hàng đợi.
- [Matrix](../../results/s2/matrix.json) · [Scaling W1](../../results/s2/scale_w1_processes.json) · [Shard](../../results/s2/shard.json) · [CPU policy](../../results/s2/autoscale_cpu_sim.json) · [Queue policy](../../results/s2/autoscale_queue_sim.json) · [Mã demo spawn](../../lab/s2/demo_spawn.py)

### S3 — Thiết kế scale

Ứng dụng LogiX-VN sử dụng ResNet-18 để phân loại ảnh kiện hàng.

Kiến trúc được thiết kế cho tải đỉnh 1.000 request/giây với mục tiêu P95 250 ms, gồm tầng tiền xử lý CPU và tầng suy luận GPU.

Số replica CPU từ 2–6, số replica GPU từ 1–2. Tầng GPU sử dụng autoscaling dựa trên queue depth.

Tám nhóm yêu cầu thiết kế được trình bày trong DESIGN.md. Các thông số cấu hình nằm trong [design.yaml](../../submission/s3/design.yaml) và hai manifest GPU nằm trong thư mục manifests/.

- LogiX-VN thiết kế cho **1.000 request/s** và mục tiêu P95 **250 ms**. Sizing đỉnh **6 replica CPU**, **2 replica GPU**.
- [Thiết kế Markdown](../../submission/s3/DESIGN.md) · [Deployment GPU](../../submission/s3/manifests/gpu-deployment.yaml) · [HPA GPU](../../submission/s3/manifests/gpu-autoscaler.yaml)

## 4. Quyết định kỹ thuật

Ba quyết định có thể phân tích trong báo cáo:
| Quyết định | Cơ sở |
| --- | --- |
| Sử dụng BF16 khi train | Tăng throughput 15,2%, giữ agreement 100% |
| Tăng inference batch lên 64 | Throughput đạt 5.080,4 ảnh/s |
| Autoscaling theo queue | P95 chờ giảm từ 200 xuống 1 giây trong mô phỏng |

Nếu tải đỉnh tăng từ **1.000 lên 1.200 request/s**, tầng tiền xử lý vẫn nhận toàn bộ lưu lượng. Với năng lực **250 request/s mỗi replica** và mức sử dụng mục tiêu **70%**, số replica CPU cần thiết là **⌈1.200 ÷ (250 × 0,70)⌉ = 7**, tăng từ **6 replica** ở tải thiết kế. [Giả định sizing](../../submission/s3/design.yaml)

## 5. Khó khăn và cách xử lý

Các vấn đề có bằng chứng hoặc cơ sở từ những file hiện tại gồm:
- Tối ưu không phải lúc nào cũng tăng hiệu năng: Thử nghiệm gom thao tác chuyển loss về CPU làm throughput giảm 17,2%. Cấu hình đó không được chọn để export.
- Chi phí multiprocessing: Kết quả W1 chỉ đạt 2,67× trong matrix, thấp hơn dự đoán 5×. Điều này cho thấy cần tính đến overhead khi sử dụng process trên Windows.
- Chuyển benchmark thành thiết kế production: Throughput GPU đo trong lab chưa phản ánh toàn bộ dịch vụ thực tế. Thiết kế sử dụng hệ số dự phòng và cần load test để xác nhận.

## 6. Tự đánh giá

Tự đánh giá hoàn thành đầy đủ bài lab. `run.py grade` trả **63/67 điểm tự kiểm**. Tăng tốc suy luận **1,59×** và train **1,15×** còn dưới hai ngưỡng thực hành lần lượt **2,0×** và **1,2×**. [Rubric](../../RUBRIC.md)

### Công cụ AI đã dùng

- **OpenAI Codex** — hỗ trợ kiểm tra repo, phân tích lỗi, gợi ý thay đổi code, chạy benchmark và kiểm tra kết quả.
- **Gemini** — hỗ trợ giải thích GIL, định luật Amdahl, GPU profiling, autoscaling, sizing và phân tích số liệu.

Kiểm chứng cá nhân: đối chiếu code, kết quả benchmark, lịch sử commit và các giả định thiết kế.

## 7. Tài liệu tham khảo

- [VinUni AI20K Lab 17](https://github.com/VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform) — yêu cầu, template, rubric và benchmark.
- PyTorch 2.14 · [CUDA](https://docs.pytorch.org/docs/2.14/notes/cuda.html) · [Mixed precision](https://docs.pytorch.org/docs/2.14/amp.html) · [Multiprocessing](https://docs.pytorch.org/docs/2.14/notes/multiprocessing.html).
- [Python threading](https://docs.python.org/3.11/library/threading.html) — GIL và threads.
- [Python multiprocessing](https://docs.python.org/3.11/library/multiprocessing.html) — processes và spawn.
- [Python asyncio](https://docs.python.org/3.11/library/asyncio.html) — xử lý bất đồng bộ.
- [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/) — cơ chế autoscaling.
- [NVIDIA Kubernetes Device Plugin](https://github.com/NVIDIA/k8s-device-plugin) — cấp phát GPU trong Kubernetes.
