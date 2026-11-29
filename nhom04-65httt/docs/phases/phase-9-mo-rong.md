# Phase 9 – Phần mở rộng (nếu còn thời gian)

| | |
|---|---|
| **Phụ trách** | Theo thời gian còn lại của từng người |
| **Thời gian** | Chỉ làm sau khi phase 1–8 đã xong |
| **Mục trong đề cương** | 4 (phần mở rộng), 5.2 |

## Hạng mục

| Hạng mục | Mô tả | Gần với phase |
|---|---|---|
| Thêm nguồn Phongtro.vn | Lấy URL qua sitemap, đọc dữ liệu Next.js; có SĐT đầy đủ | 2 |
| Thêm nguồn Alonhadat | Crawl4AI/Scrapy, tối đa 20 tin/lượt, giãn ≥ 10 giây (bị 429 nếu nhanh hơn) | 2 |
| Facebook qua extension | Môi giới tự bôi đen bài và gửi về webhook, không dùng bot | 2 |
| Node-RED | Điều phối thay cho APScheduler | 7 |
| PhoBERT tinh chỉnh | So sánh với mô hình bóc tách hiện tại | 4 |
| Chống trùng nâng cao | Theo địa chỉ và ảnh: Splink, datasketch, imagehash | 3 |
| Vòng phản hồi | Nhãn xác minh trong CRM dùng để huấn luyện lại Owner Score | 4, 5 |
| Chatbot hỏi đáp | Gemini chọn truy vấn mẫu viết sẵn và điền tham số, không tự sinh SQL | 6 |

## Không làm (ngoài phạm vi)
- Batdongsan.com.vn (Cloudflare), Muaban.net (SĐT bị che và mã hóa).
- Nhóm Facebook kín, đăng nhập tài khoản để thu thập, vượt captcha.
- Tự động gọi điện hoặc nhắn tin hàng loạt cho chủ nhà.
- Định giá bất động sản, hợp đồng, thanh toán, ứng dụng di động.
