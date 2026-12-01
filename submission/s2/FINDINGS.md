# S2 · Kết quả chạy song song và autoscaling

## Dự đoán và matrix

[Dự đoán 8 worker](predictions.yaml) được lưu ở commit `a886f1d` trước khi chạy [matrix chính thức](../../results/s2/matrix.json). Mỗi hệ số dưới đây lấy thời gian tuần tự của cùng workload chia cho thời gian của chế độ tương ứng.

| Workload | Chế độ | Dự đoán | Đo được |
|---|---|---:|---:|
| W1 | threads | 0,90× | 1,00× |
| W1 | processes | 5,00× | 2,67× |
| W1 | async | 0,90× | 1,01× |
| W2 | threads | 4,50× | 7,59× |
| W2 | processes | 2,75× | 2,62× |
| W2 | async | 0,90× | 1,00× |
| W3 | threads | 6,75× | 8,87× |
| W3 | processes | 5,25× | 6,69× |
| W3 | async | 7,25× | 8,05× |

### W1 · Python thuần

Processes đạt 2,67×, thấp hơn mức dự đoán 5×. Mặc dù mỗi process có thể tận dụng một nhân CPU độc lập, chi phí khởi tạo process bằng spawn trên Windows, truyền dữ liệu và phân phối công việc làm giảm hiệu quả song song hóa.

Threads và async đều chỉ đạt xấp xỉ 1×, phù hợp với đặc điểm tác vụ tính toán bằng Python thuần và giới hạn của GIL. [Cách đo W1](../../lab/s2/measure.py)

### W2 · SHA-256

Threads đạt 7,59×, cao hơn dự đoán 4,5×. Thư viện C thực hiện SHA-256 có thể giải phóng GIL khi xử lý dữ liệu đủ lớn, cho phép nhiều thread thực hiện tính toán đồng thời. [Python hashlib](https://docs.python.org/3.11/library/hashlib.html)

Processes chỉ đạt 2,62× do có thêm chi phí khởi tạo và truyền dữ liệu giữa các tiến trình.

### W3 · Remote call

Threads đạt 8,87× và async đạt 8,05×, cao hơn dự đoán ban đầu. Đây là workload chịu giới hạn bởi I/O nên các worker có thể thực hiện yêu cầu khác trong thời gian chờ socket.

Threads nhanh hơn async trong lần đo này. Điều đó cho thấy async không phải lúc nào cũng là phương án nhanh nhất. Kết quả vượt 8× với 8 worker cũng cần được xem xét cùng sai số đo, thời gian baseline và các chi phí cố định, thay vì khẳng định hệ thống có khả năng song song hóa vượt giới hạn lý thuyết.

## Scaling W1 và định luật Amdahl

| Process | Thời gian (s) | Speed-up so với 1 process | Hiệu suất |
|---:|---:|---:|---:|
| 1 | 1,652 | 1,00× | 100,0% |
| 2 | 0,956 | 1,73× | 86,4% |
| 4 | 0,634 | 2,61× | 65,1% |
| 8 | 0,531 | 3,11× | 38,9% |

Khớp bình phương tối thiểu trên các điểm 2, 4 và 8 process theo mô hình `t(n)/t(1) = s + (1 − s)/n` cho **s ≈ 0,197**. [Dữ liệu scaling gốc](../../results/s2/scale_w1_processes.json)

Hệ số tuần tự ước lượng s ≈ 0,197 cho thấy khoảng 19,7% thời gian thực thi được mô hình Amdahl xem là phần không thể tăng tốc bằng cách tăng số process.

Hiệu suất giảm từ 86,4% với 2 process xuống 38,9% với 8 process. Điều này cho thấy việc tăng số worker không mang lại mức cải thiện tỷ lệ thuận.

Hệ số trên không chỉ phản ánh phần code tuần tự mà còn có thể bao gồm chi phí khởi tạo process, giao việc, truyền dữ liệu và đồng bộ kết quả.

Theo mô hình Amdahl, giới hạn tăng tốc lý thuyết khi số worker tiến đến vô hạn.

$$
S_{\max}=\frac{1}{0,197}\approx5,08
$$

Do đó, tăng worker vô hạn không đồng nghĩa với tăng hiệu năng vô hạn. Giá trị 5,08× là giới hạn theo mô hình khớp từ phép đo hiện tại, không phải giới hạn đã được thực nghiệm chứng minh.

## So sánh autoscale

Hai policy chạy cùng trace, seed 1365 và cold start **0,197 s** lấy từ S1. SLO của mô phỏng là **2 s chờ hàng đợi**. [Mô hình và công thức chi phí](../../lab/s2/sim.py)

| Policy và dữ liệu gốc | P95 chờ (s) | Worker-giây | Vi phạm SLO | Chi phí mô phỏng |
|---|---:|---:|---:|---:|
| [CPU](../../results/s2/autoscale_cpu_sim.json) | 200 | 286 | 95,46% | 44.547,0 |
| [Hàng đợi](../../results/s2/autoscale_queue_sim.json) | 1 | 525 | 0,00% | 525,0 |

Policy dựa trên CPU có thể phản ứng chậm khi số lượng tác vụ chờ tăng nhanh, vì mức sử dụng CPU không phải lúc nào cũng phản ánh trực tiếp lượng công việc tồn đọng.

Policy dựa trên hàng đợi sử dụng queue depth để nhận biết nhu cầu xử lý, từ đó tăng số worker sớm hơn.

Mặc dù Queue policy sử dụng nhiều hơn khoảng 83,6% worker-giây, nó giảm P95 thời gian chờ tới 99,5% và loại bỏ vi phạm SLO trong mô phỏng. Tổng chi phí mô phỏng thấp hơn đáng kể vì tránh được phần phạt liên quan đến vi phạm SLO.

Trong môi trường thực tế, cold start có thể dài hơn 0,197 giây do cần tải container, cấp phát GPU và nạp model. Vì vậy, cần duy trì số worker tối thiểu và chủ động scale trước giờ cao điểm.

## Kiểm tra sharding

Đã xử lý đúng một lần **6.000/6.000 kiện**, với **0 mất**, **0 trùng** và độ lệch tải **1,031×**. [Kết quả shard](../../results/s2/shard.json) · [Export S2](../../results/s2.json)
