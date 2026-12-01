# S1 · Tối ưu pipeline GPU

## Baseline và chẩn đoán

Profile baseline cho thấy thời gian chờ dữ liệu trung vị là **3,52 ms**, trong khi nhóm thao tác truyền dữ liệu, tính toán và đồng bộ mất **14,96 ms**. [Profile baseline](../../results/s1/profile_baseline_summary.json)

Nhóm thao tác thứ hai chiếm khoảng 81% tổng thời gian của hai thành phần được đo, vì vậy nên ưu tiên khảo sát khả năng tối ưu tính toán GPU và việc đồng bộ CPU–GPU.

Tuy nhiên, profile này chưa tách riêng thời gian truyền dữ liệu, tính toán và đồng bộ nên chưa đủ cơ sở để khẳng định thao tác cụ thể nào là nút thắt lớn nhất.

## Các lượt đo

| Tag và số đo gốc | Commit mã | Train (ảnh/s) | Suy luận (ảnh/s) | P95 batch (ms) | Cold start (s) | Loss TB 20% bước cuối | Agreement |
|---|---|---:|---:|---:|---:|---:|---:|
| [baseline](../../results/s1/bench_baseline.json) | `bb2df94` | 982,7 | 3.191,3 | 4,09 | 0,106 | 1,9307 | 100% |
| [train-bf16](../../results/s1/bench_train-bf16.json) | `0198e12` | 1.132,4 | 3.192,2 | 3,30 | 0,149 | 1,8584 | 100% |
| [infer-batch64](../../results/s1/bench_infer-batch64.json) | `0860fe0` | 1.125,4 | 5.080,4 | 4,01 | 0,197 | 1,8584 | 100% |
| [train-defer-loss](../../results/s1/bench_train-defer-loss.json) | `68068f2` | 931,6 | 3.728,1 | 6,01 | 0,259 | 1,8584 | 100% |

Ngưỡng của lab là agreement ≥98% và loss trung bình 20% bước cuối ≤2,2203 theo baseline. P95 trong bảng là độ trễ mỗi batch suy luận. [Ngưỡng kiểm tra](../../grader/evaluate.py)

### BF16 chỉ ở train

**Giả thuyết trước khi đo.** Nhóm truyền dữ liệu, tính toán và đồng bộ chiếm phần lớn thời gian trong profile baseline, nên lượt này kiểm tra phần tính toán khi train. RTX 4060 Laptop hỗ trợ BF16. Nếu dùng autocast BF16 cho forward và tính loss, các phép convolution phù hợp có thể chạy nhanh hơn và tăng throughput train. Lượt thử giữ nguyên batch, cấu hình nạp dữ liệu và suy luận FP32. Chi phí chuyển kiểu có thể làm giảm lợi ích, còn thay đổi độ chính xác số có thể làm loss tăng. Benchmark dùng throughput train và loss để đối chiếu với baseline. Agreement là tỷ lệ dự đoán trùng với bản tham chiếu FP32 dùng checkpoint của cùng lượt. [Cách tính agreement](../../lab/s1/bench.py) [Profile baseline](../../results/s1/profile_baseline_summary.json) · [GPU stack](STACK.md)

| Chỉ số | Baseline | BF16 |
| --- | ---: | ---: |
| Train throughput | 982,7 | 1.132,4 ảnh/s |
| Loss | 1,9307 | 1,8584 |
| Agreement | 100% | 100% |

Throughput tăng 15,2%, loss vẫn thấp hơn ngưỡng 2,2203 và agreement đạt 100%. Điều này cho thấy BF16 mang lại cải thiện hiệu năng mà không vi phạm các điều kiện kiểm tra tính đúng đắn của bài lab.

### Batch suy luận 16 → 64

Throughput suy luận đạt **1,59×** so với lượt `train-bf16`.

Tăng batch size giúp GPU xử lý nhiều ảnh trong một lượt, tận dụng tài nguyên tính toán tốt hơn và giảm chi phí cố định tính trên mỗi ảnh.

Throughput suy luận tăng khoảng 59,2% so với lượt `train-bf16`. Đổi lại, P95 mỗi batch tăng từ 3,30 ms lên 4,01 ms và cold start tăng từ 0,149 giây lên 0,197 giây.

Đây là sự đánh đổi giữa khả năng xử lý nhiều ảnh và độ trễ của mỗi batch. P95 batch trong benchmark không tương đương với độ trễ đầu cuối của từng request trong dịch vụ thực tế.

### Gom các lần chuyển loss về CPU

Throughput train giảm **17,2%** so với `infer-batch64`. Danh sách loss trong hai kết quả đo trùng nhau.

Giả thuyết ban đầu của kỹ thuật này là giảm số lần chuyển loss về CPU sẽ hạn chế việc đồng bộ GPU, từ đó cải thiện tốc độ huấn luyện.

Tuy nhiên, throughput thực tế giảm từ 1.125,4 xuống 931,6 ảnh/s, tương đương giảm 17,2%. Danh sách loss không thay đổi, cho thấy kết quả tính toán vẫn được duy trì nhưng hiệu năng không cải thiện.

Các nguyên nhân có thể gồm chi phí quản lý tensor, cách tổ chức bộ nhớ, biến động nhiệt độ hoặc xung nhịp GPU. Do chỉ có một lượt đo, chưa đủ bằng chứng để xác định chính xác nguyên nhân. Cấu hình này không được chọn để export.

## Chọn cấu hình export

Tag `infer-batch64` được dùng trong [export S1](../../results/s1.json).

Cấu hình infer-batch64 phù hợp khi ưu tiên throughput suy luận, vì đạt 5.080,4 ảnh/s, agreement 100% và loss 1,8584 nằm trong giới hạn.

So với cấu hình train-bf16, cấu hình này có P95 batch và cold start cao hơn nhưng khả năng xử lý ảnh tốt hơn đáng kể. Đối với ứng dụng phân loại ảnh kiện hàng có lưu lượng lớn, throughput là yếu tố quan trọng để tránh tích tụ yêu cầu.

Cần lưu ý rằng nếu ứng dụng ưu tiên độ trễ thấp hơn throughput, cấu hình train-bf16 vẫn là một lựa chọn đáng cân nhắc.
