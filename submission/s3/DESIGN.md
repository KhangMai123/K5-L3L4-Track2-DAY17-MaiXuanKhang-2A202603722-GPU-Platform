# LogiX-VN · Thiết kế scale hệ thống

## 1. Ứng dụng và tải

Hệ thống AI phân loại ảnh kiện hàng cho nhân viên kho vận bằng ResNet-18. Kịch bản trong YAML mở rộng từ 1 lên 100 camera, mỗi camera gửi tối đa 10 ảnh/s. Tải đỉnh **1.000 request/s**, tải trung bình **250 request/s**, giờ cao điểm kéo dài **2 giờ/ngày** và SLO đầu cuối là **P95 ≤250 ms**.

LogiX-VN là hệ thống sử dụng AI để phân loại ảnh kiện hàng, hỗ trợ nhân viên kho vận giảm công việc kiểm tra thủ công.

Kịch bản thiết kế giả định hệ thống phục vụ 100 camera, mỗi camera gửi tối đa 10 ảnh/giây, tương đương tải đỉnh 1.000 request/giây.

Tải trung bình được giả định là 250 request/giây, với hai giờ cao điểm mỗi ngày khi lượng kiện hàng cần xử lý tăng mạnh.

Mục tiêu P95 không vượt quá 250 ms nhằm hỗ trợ quá trình phân loại gần thời gian thực, hạn chế ảnh hưởng đến hoạt động của dây chuyền.

Đây là giả định phục vụ bài toán thiết kế, không phải dữ liệu vận hành của một kho hàng thực tế.

## 2. Nút thắt và nguồn số liệu

Bước nhận ảnh từ camera qua load balancer đến API có thể bị giới hạn bởi I/O mạng. Thời gian nhận đủ ảnh phụ thuộc vào kích thước ảnh, băng thông khả dụng và độ trễ đường truyền. Sau đó, CPU giải mã và tiền xử lý ảnh, còn GPU chạy suy luận ResNet-18. Khi kiểm thử tải, cần đo riêng P95 thời gian tải ảnh để đối chiếu với ngân sách **30 ms** cho bước nhận ảnh.

- S1 đo **5.080,4 ảnh/s** ở batch 64 và cold start **0,197 s** trên RTX 4060 Laptop. [Export S1](../../results/s1.json)
- S2 ghi P95 chờ **1 s** với policy hàng đợi và **200 s** với policy CPU. Đây là thời gian chờ trong mô phỏng. [Export S2](../../results/s2.json)

Kết quả S1 cung cấp cơ sở ước lượng năng lực suy luận của GPU. Kết quả S2 hỗ trợ lựa chọn cơ chế autoscaling theo hàng đợi.

Tuy nhiên, benchmark S1 chưa đại diện đầy đủ cho dịch vụ production vì chưa tính toàn bộ chi phí mạng, API, giải mã ảnh và thời gian chờ ghép batch.

Cần kiểm thử tải đầu cuối trước khi xác nhận hệ thống đáp ứng 1.000 request/giây và SLO 250 ms.

## 3. Sizing

Cả hai tầng nhận 100% tải đỉnh. Số replica tính bằng `ceil(λ × share / (X × ρ))`. Số request trung bình trong tầng tính theo định luật Little `L = λ × share × W`. Cột cuối là số lượt đến trong thời gian khởi động trước khi trừ lượng replica Ready xử lý được.

| Tầng | Giới hạn | X (request/s/replica) | Mục tiêu ρ | Replica tối thiểu | Replica đỉnh | W trung bình (ms) | L (request) | Cold start pod giả định (s) | Lượt đến trong cold start |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `api-preprocessing` | CPU | 250,00 | 70% | 2 | 6 | 40 | 40 | 2 | 2.000 |
| `gpu-inference` | GPU | 1.270,11 | 70% | 1 | 2 | 40 | 40 | 5 | 5.000 |

Giả định mỗi replica có bốn worker, mỗi tác vụ tiền xử lý cần 16 ms.

$$
X_{CPU}=\frac{4}{0,016}=250\text{ request/s}
$$

$$
N_{CPU}=\left\lceil\frac{1000}{250\times0,7}\right\rceil=6
$$

Tầng GPU:

Sử dụng 25% throughput benchmark để dự phòng chi phí phục vụ thực tế.

$$
X_{GPU}=5080,424\times0,25=1270,106
$$

$$
N_{GPU}=\left\lceil\frac{1000}{1270,106\times0,7}\right\rceil=2
$$

Hệ số 25% là giả định bảo thủ, chưa được kiểm chứng bằng load test trên dịch vụ thật.

Theo định luật Little, với độ trễ trung bình giả định 40 ms cho mỗi tầng:

$$
L=1000\times0,04=40
$$

Mỗi tầng có trung bình 40 request đang được xử lý hoặc chờ xử lý tại thời điểm tải đỉnh.

### Ngân sách độ trễ đầu cuối tham khảo

| Hạng mục | Ngân sách (ms) |
| --- | ---: |
| Nhận ảnh qua mạng | 30 |
| Tiền xử lý CPU | 40 |
| Chờ queue và ghép batch | 80 |
| Suy luận GPU | 40 |
| Trả kết quả | 30 |
| Dự phòng | 30 |
| **Tổng** | **250** |

#### Thời gian chờ ghép batch tối đa

Ngân sách **80 ms** bao gồm cả thời gian trong hàng đợi GPU và thời gian ghép batch. Với mỗi request, lấy 80 ms trừ thời gian request đã chờ trong hàng đợi. Giới hạn thời gian ghép batch là **max(0 ms, 80 ms − thời gian đã chờ)**. Ví dụ, request đã chờ **60 ms** chỉ còn được chờ ghép batch tối đa **20 ms**.

Nếu thử batch tối đa 64 như cấu hình tham chiếu S1, chốt batch khi đủ ảnh hoặc khi request có hạn gần nhất hết thời gian chờ còn lại, kể cả khi batch chưa đầy. Với hai replica chia đều tải đỉnh, mỗi replica nhận khoảng 500 request/s. Ở tốc độ đến đều đó, ảnh đầu tiên cần khoảng **126 ms** để đợi thêm 63 ảnh, vượt ngân sách 80 ms ngay cả khi hàng đợi rỗng. Giới hạn thiết kế cần được kiểm chứng bằng đo P95 đầu cuối tại tải đỉnh. [Cấu hình S1 đã đo](../../results/s1.json)

## 4. Kiến trúc và tín hiệu scale

Cả hai tầng dùng Deployment. Tầng API scale theo CPU. Tầng GPU scale theo độ dài hàng đợi.

Ảnh được gửi từ camera qua load balancer đến tầng API để kiểm tra và tiền xử lý. Sau đó tác vụ được đưa vào hàng đợi để GPU worker lấy và thực hiện suy luận.

```mermaid
flowchart LR
    Camera["Camera"] --> LB["Load balancer"]
    LB --> API["API và tiền xử lý CPU"]
    API --> Queue["Hàng đợi"]
    Queue --> Inference["GPU worker suy luận"]
    Inference --> Result["Kết quả phân loại"]
```

Tầng CPU có thể sử dụng HPA dựa trên mức sử dụng CPU mục tiêu 70%. Tầng GPU sử dụng metric queue depth để quyết định tăng hoặc giảm replica.

Có thể khảo sát ngưỡng 50 tác vụ chờ trên mỗi GPU worker làm điểm bắt đầu hiệu chỉnh autoscaling. Ngưỡng chính thức cần phù hợp với manifest, năng lực xử lý thực tế và ngân sách độ trễ.

Khi hàng đợi đầy, hệ thống cần giới hạn tốc độ tiếp nhận, thực hiện backpressure và thông báo quá tải thay vì để hàng đợi tăng không giới hạn.

## 5. GPU và cách chia sẻ

YAML chọn **NVIDIA RTX 4060 8GB**, **1 GPU dedicated mỗi replica**, tối đa **2 replica GPU** trong kịch bản tải đỉnh.

Cấu hình đích trong thiết kế là RTX 4060 8 GB. Số liệu tham chiếu S1 được đo trên RTX 4060 Laptop GPU thuộc cùng họ GPU. [GPU được ghi trong export S1](../../results/s1.json)

Mỗi GPU replica sử dụng một GPU riêng theo cơ chế dedicated để hạn chế tranh chấp VRAM và biến động hiệu năng giữa các workload.

Time-slicing có thể tăng khả năng chia sẻ GPU nhưng không cung cấp mức cô lập bộ nhớ tương đương GPU riêng. RTX 4060 cũng không hỗ trợ MIG. [NVIDIA Device Plugin](https://github.com/NVIDIA/k8s-device-plugin) · [GPU hỗ trợ MIG](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/supported-gpus.html)

Nếu nhiều nhóm sử dụng chung Kubernetes cluster, có thể áp dụng ResourceQuota theo namespace, NVIDIA Device Plugin và node selector để điều phối GPU phù hợp.

Thiết kế tải đỉnh yêu cầu tối thiểu hai GPU vật lý khả dụng.

## 6. Manifest Kubernetes

- [Deployment suy luận GPU](manifests/gpu-deployment.yaml) khai báo yêu cầu và giới hạn 1 GPU, dùng endpoint /readyz của ứng dụng.
- [HPA tầng GPU](manifests/gpu-autoscaler.yaml) đặt khoảng 1–2 replica và nhận metric hàng đợi qua API external metrics.

Hai manifest đã được kiểm schema offline. Deployment dùng image minh họa và HPA cần adapter cung cấp metric của ứng dụng.

Deployment GPU khai báo một GPU cho mỗi pod và sử dụng readiness probe tại /readyz để xác định khi nào ứng dụng đã tải model và sẵn sàng nhận yêu cầu.

Container image thực tế cần chứa ứng dụng suy luận, thư viện PyTorch có CUDA tương thích và mô hình ResNet-18.

HPA sử dụng external metrics để lấy thông tin độ dài hàng đợi. Môi trường Kubernetes cần có bộ thu thập metric và adapter cung cấp metric này cho HPA.

Hai manifest hiện tại là bản thiết kế được kiểm tra schema offline. Chưa có bằng chứng cho thấy container image và toàn bộ hệ thống đã được triển khai thành công trên Kubernetes cluster thật.

## 7. Hỏng hóc và phản ứng

Các tình huống đã nêu trong [design.yaml](design.yaml).

| Tình huống | Cách phát hiện | Cách phản ứng |
| --- | --- | --- |
| GPU hết VRAM khi kích thước batch ảnh quá lớn. | Theo dõi GPU memory utilization, lỗi CUDA OOM và số lần container khởi động lại. | Giảm kích thước batch, giới hạn số yêu cầu đồng thời và chuyển tác vụ sang replica GPU còn khả dụng. |
| Hàng đợi ảnh tăng đột biến trong giờ cao điểm. | Theo dõi queue depth, tốc độ tăng hàng đợi và P95 latency. | Tăng replica GPU dựa trên độ dài hàng đợi, chủ động mở rộng trước giờ cao điểm và giới hạn tốc độ tiếp nhận khi quá tải. |
| GPU worker chưa tải xong mô hình ResNet-18 nhưng nhận yêu cầu. | Kiểm tra readiness probe và trạng thái tải mô hình. | Chỉ chuyển yêu cầu tới worker đã sẵn sàng, giữ tác vụ trong hàng đợi cho đến khi worker mới hoàn tất khởi tạo. |
| Ảnh kiện hàng bị hỏng hoặc không đúng định dạng. | Theo dõi lỗi giải mã ảnh, kích thước ảnh bất thường và tỷ lệ request lỗi. | Kiểm tra dữ liệu ở tầng API, từ chối ảnh không hợp lệ và không đưa chúng vào hàng đợi GPU. |
| Một replica GPU ngừng hoạt động trong lúc phân loại kiện hàng. | Theo dõi heartbeat, liveness probe và số tác vụ chưa được xác nhận. | Đưa tác vụ chưa hoàn thành trở lại hàng đợi, chuyển sang replica khỏe mạnh và khởi tạo worker thay thế. |

### Khi mất một replica lúc tải đỉnh

- `api-preprocessing` còn **875,00 request/s** ở mức sử dụng mục tiêu.
- `gpu-inference` còn **889,07 request/s** ở mức sử dụng mục tiêu.

Khi một GPU replica ngừng hoạt động tại tải đỉnh, replica còn lại chỉ đáp ứng khoảng 889,07 request/giây tại mức sử dụng mục tiêu 70%.

Mức thiếu hụt so với năng lực mục tiêu là khoảng 110,93 request/giây. Hệ thống có thể tạm thời vượt mức sử dụng mục tiêu, giới hạn đầu vào hoặc khởi tạo worker thay thế tùy tình trạng thực tế.

Để hạn chế xử lý trùng, mỗi kiện hàng cần có mã định danh riêng. Worker chỉ xác nhận hoàn thành tác vụ sau khi kết quả được lưu thành công, đồng thời hệ thống lưu kết quả cần hỗ trợ xử lý lặp an toàn (idempotency).

## 8. Chi phí và phương án rẻ hơn

| Kịch bản | GPU-giờ/ngày |
|---|---:|
| Một GPU cả ngày | 24 |
| Hai GPU cả ngày | 48 |
| 22 giờ một GPU, 2 giờ hai GPU | 26 |

Theo giá GPU giả định **0,40 USD/giờ**, lịch 22/2 dùng khoảng **10,40 USD/ngày**. Với **21.600.000 request/ngày**, chi phí GPU là **0,000481481 USD/1.000 request**.

Phương án autoscaling sử dụng một GPU trong 22 giờ và hai GPU trong hai giờ cao điểm.

$$
C=(22\times1+2\times2)\times0,4
$$

Chi phí GPU dự kiến là 10,40 USD/ngày, giảm khoảng 45,8% so với duy trì hai GPU cả ngày.

Phương án rẻ hơn là chỉ duy trì một GPU cả ngày, với chi phí 9,60 USD/ngày. Tuy nhiên, ở tải đỉnh, mức sử dụng dự kiến sẽ tăng lên khoảng 78,7%, vượt mục tiêu 70% và không có GPU dự phòng khi xảy ra lỗi.

Vì vậy, phương án autoscaling có sự cân bằng tốt hơn giữa chi phí, khả năng xử lý và độ ổn định.

Đơn giá 0,40 USD/giờ là giả định thiết kế. Chi phí trên chưa bao gồm CPU, RAM, mạng và lưu trữ.
