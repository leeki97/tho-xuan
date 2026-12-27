# -*- coding: utf-8 -*-
"""Nạp tài liệu thuyết trình khí tượng không quân và hiển thị modal."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

import streamlit as st

from airports import PRESENTATION_DIR


def _clean_tab_title_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r"^\d+[\s._-]+", "", stem)
    return stem.replace("_", " ").strip() or Path(filename).stem


# Default to compact previews; users can choose full reading size.
_COMPACT_IMAGE_WIDTH = 360
_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/bmp", "image/tiff", "image/webp"}
_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _embedded_images(element, part):
    """Read local Word images, including floating drawings and legacy VML."""
    seen = set()
    for node in element.iter():
        name = node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""
        if name not in {"blip", "imagedata"}:
            continue
        rel = node.get(_REL_NS + "embed") or node.get(_REL_NS + "id")
        if not rel or rel in seen:
            continue
        seen.add(rel)
        image_part = part.related_parts.get(rel)
        if image_part is not None and image_part.content_type in _IMAGE_TYPES:
            yield image_part.blob


def _read_presentation_blocks(file_path: Path) -> list[str | bytes]:
    suffix = file_path.suffix.lower()
    if suffix in (".md", ".txt"):
        content = file_path.read_text(encoding="utf-8").strip()
        return [content] if content else []
    if suffix == ".docx":
        try:
            import docx  # type: ignore
            from docx.table import Table
            from docx.text.paragraph import Paragraph
        except ImportError:
            return [
                f"File `{file_path.name}` là định dạng `.docx`. "
                "Hãy thêm `python-docx` vào `requirements.txt` hoặc lưu file dưới dạng `.md` / `.txt`."
            ]

        doc = docx.Document(str(file_path))
        blocks: list[str | bytes] = []
        text_parts: list[str] = []

        def flush_text() -> None:
            if text_parts:
                blocks.append("\n\n".join(text_parts))
                text_parts.clear()

        # Keep each picture next to the surrounding text, in document order.
        for element in doc.element.body:
            if element.tag.endswith("}p"):
                paragraph = Paragraph(element, doc)
                if paragraph.text.strip():
                    text_parts.append(paragraph.text.strip())
            elif element.tag.endswith("}tbl"):
                table = Table(element, doc)
                for row in table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    if any(cells):
                        text_parts.append(" | ".join(cells))
            else:
                continue

            for image in _embedded_images(element, doc.part):
                flush_text()
                blocks.append(image)

        flush_text()
        return blocks
    return [f"Chưa hỗ trợ đọc định dạng `{suffix}`."]


def load_presentation_tabs(folder: Path = PRESENTATION_DIR) -> List[tuple[str, list[str | bytes]]]:
    if not folder.exists() or not folder.is_dir():
        return []

    supported_exts = {".md", ".txt", ".docx"}
    files = sorted(
        [
            p
            for p in folder.iterdir()
            if p.is_file()
            and p.suffix.lower() in supported_exts
            and p.name.lower() != "readme.md"
        ],
        key=lambda p: p.name.lower(),
    )

    tabs_data: List[tuple[str, list[str | bytes]]] = []
    for f in files:
        title = _clean_tab_title_from_filename(f.name)
        content = _read_presentation_blocks(f)
        if content:
            tabs_data.append((title, content))
    return tabs_data


def _document_image_styles(compact: bool) -> str:
    # Scoped to document dialog: never resize forecast charts/maps.
    limits = (
        f"max-width: min(100%, {_COMPACT_IMAGE_WIDTH}px) !important; "
        "max-height: min(33vh, 280px) !important;"
        if compact else
        "max-width: 100% !important; max-height: none !important;"
    )
    return f"""
<style>
[role="dialog"] [data-testid="stImage"] img,
[role="dialog"] [data-testid="stMarkdownContainer"] img {{
    {limits}
    width: auto !important;
    height: auto !important;
    object-fit: contain;
    display: block;
    margin: 0.35rem auto;
}}
</style>
"""


def _render_document_blocks(blocks: list[str | bytes], compact: bool) -> None:
    for block in blocks:
        if isinstance(block, bytes):
            # Keep original image data; resize display only. Streamlit also
            # provides its own fullscreen image viewer where available.
            st.image(block, width=_COMPACT_IMAGE_WIDTH if compact else "stretch")
        else:
            st.markdown(block)


def _render_default_presentation_tabs() -> None:
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📂 Nguồn số liệu",
        "🧮 Công thức & Thuật toán",
        "🌱 Tinh chỉnh theo mùa & địa hình",
        "☁️ 10 loại mây & Cb",
        "🎯 Kết quả đạt được",
        "🚀 Ứng dụng thực tế",
    ])

    with tab1:
        st.markdown(
            "**1. Hệ thống Mô hình Số trị Toàn cầu (NWPs):**\n\n"
            "- Sử dụng API mô hình số trị độ phân giải cao **Open-Meteo**, kết hợp dữ liệu từ các trung tâm dự báo hàng đầu thế giới: **ECMWF** (Châu Âu), **GFS** (Mỹ) và **ICON** (Đức).\n"
            "- Đọc DATA gốc 10 ngày, từng giờ: trường bề mặt, 850/700 hPa và hồ sơ độ phủ mây–độ cao địa thế vị tại 16 mực áp suất khi có. Không đọc sản phẩm SANBAY.\n\n"
            "**2. Danh mục 21 biến khí tượng chuyên sâu được khai thác:**\n"
            "- *Nhiệt độ & Điểm sương:* Nhiệt độ không khí ở độ cao 2 mét (`temperature_2m`), nhiệt độ điểm sương (`dew_point_2m`).\n"
            "- *Hệ thống mây:* Lượng mây tổng cộng (`cloud_cover`), lượng mây tầng thấp, mây tầng trung và mây tầng cao.\n"
            "- *Động lực học & Đối lưu:* Năng lượng đối lưu khả dụng (`cape`), vận tốc chuyển động thẳng đứng tại mực 700hPa (`vertical_velocity_700hPa`).\n"
            "- *Độ ẩm tầng cao:* Độ ẩm tương đối tại mực 850hPa và 700hPa.\n"
            "- *Trường gió & Khí áp:* Tốc độ gió 10m, hướng gió, gió giật mạnh, áp suất khí quyển bề mặt, tầm nhìn xa và xác suất mưa."
        )

    with tab2:
        st.markdown(
            "**1. Chân mây và trần mây (V3.4):**\n\n"
            "- Ước lượng LCL gần 122(T−Td) m, với hệ số riêng từng điểm và tín hiệu tầng thấp. Trần mây là kịch bản có điều kiện theo độ phủ/độ ẩm; không mặc định bằng chân. Không có số liệu thẳng đứng thì không tự tạo tầm nhìn thẳng đứng.\n\n"
            "**2. Phương pháp tính độ cao Đỉnh mây:**\n\n"
            "- Tách đỉnh lớp thấp và đỉnh cao nhất. Dùng hồ sơ mây–độ cao từ DATA khi đủ mẫu liền nhau; lớp thấp có thể dùng kịch bản giới hạn bởi tầng khô 850/700 hPa. Không suy ra độ cao mây trung/cao từ tỷ lệ phủ. Dấu — nghĩa là chưa xác định.\n\n"
            "**3. Thuật toán hiệu chỉnh Tầm nhìn mượt:**\n\n"
            "- Dùng hàm chuyển tiếp mượt giữa ban ngày khô ráo và các điều kiện thuận lợi cho sương mù/mù ẩm (độ ẩm cao, điểm sương sát nhiệt độ), tránh bước nhảy đột ngột giữa các giờ.\n\n"
            "**4. Chỉ số mưa & nguy cơ dông:**\n\n"
            "- Giữ lượng mưa nguồn của giờ liền trước mốc; chỉ số 0–100 từ PoP gốc, lượng mưa và hỗ trợ ẩm, không phải xác suất đã hiệu chuẩn. Mây cao không làm tăng chỉ số. Liệt kê ngắn gọn các nhóm mây có tín hiệu; không chọn nhóm chiếm ưu thế."
        )

    with tab3:
        st.markdown(
            "**1. Phân hóa theo mùa vụ Việt Nam:**\n\n"
            "- Mùa nồm ẩm (tháng 2–4), mùa mưa dông/bão (tháng 5–10) và mùa khô/đông lạnh (tháng 11–tháng 1).\n\n"
            "**2. Phân hóa theo đặc thù địa hình sân bay:**\n\n"
            "- Điều chỉnh nhẹ xu hướng mù/sương sáng sớm và gió đêm theo nhóm địa hình (thung lũng/lòng chảo, đồng bằng, ven biển, cao nguyên)."
        )

    with tab4:
        st.markdown(
            "**1. Phân loại 10 loại mây cơ bản (theo độ cao & cấu trúc):**\n\n"
            "- **Mây cao:** **Ci** (Ti, $H \approx 8000\text{ m}$, sợi trắng mịn/tóc), **Cc** (Ti tích, $H \approx 7000\text{ m}$, hạt nếp nhăn bề ngang biểu kiến $< 10^\circ$, không bóng), **Cs** (Ti tằng, $H > 6000\text{ m}$, màn sợi/nhẵn lì, dễ tạo quầng).\n"
            "- **Mây trung ($2500\text{–}6000\text{ m}$):** **Ac** (Cao tích, khối tròn cuộn trắng xám có bóng, bề ngang biểu kiến $1^\circ\text{–}50^\circ$), **As** (Cao tằng, màn xám/xanh nhạt, nhìn mặt trời như qua kính mờ, không có quầng).\n"
            "- **Mây thấp / Mưa:** **Ns** (Vũ tằng, $H < 2500\text{ m}$, màn xám tối dày gây mưa và thời tiết phức tạp), **Sc** (Tằng tích, $1200\text{–}2500\text{ m}$, khối tròn cuộn có phần tối, bề ngang biểu kiến $> 5^\circ$, không dạng tơ sợi trừ *virga*), **St** (Tằng, $50\text{–}300\text{ m}$, lớp trắng xám chân đồng nhất, hay gây mưa phùn, không có quầng).\n"
            "- **Mây đối lưu:** **Cu** (Tích, chân $300\text{–}700\text{ m}$, đỉnh $< 4000\text{ m}$, gồm **Cufra** chân thấp $200\text{–}500\text{ m}$/có thể $< 100\text{ m}$ xấu khi hạ cánh, **Cuhum**, **Cumed**, **Cu con** đối lưu mạnh nguy hiểm cho HĐB/ATB) và **Cb** (Vũ tích, đáy $500\text{–}1000\text{ m}$, đỉnh $10\text{–}12\text{ km}$ hoặc cao hơn, nhiễu loạn mạnh, dòng thăng/giáng $\ge 30\text{ m/s}$, chớp, mưa rào/dông/mưa đá, đóng băng ở nhiệt độ âm).\n\n"
            "**2. Cách xử trí của phi công đối với Mây Cb:**\n\n"
            "- *Khi gặp Cb:* Vòng tránh cách xa **$> 10\text{ km}$**; nếu không vòng tránh được ở độ cao quy định thì vượt lên trên cách đỉnh mây **$\ge 1\text{ km}$**; trường hợp bất đắc dĩ trên địa hình bằng phẳng/đồi núi thấp ban ngày có thể bay bằng mắt dưới mây nhưng giữ cách mặt đất và cách đáy mây **$\ge 200\text{ m}$**.\n"
            "- *Khi vô tình bay vào Cb:* Tắt thiết bị vô tuyến và ăng-ten chìa ngoài; bật đèn buồng lái, sưởi máy đo áp suất và chống đóng băng; bay cao hơn hoặc thấp hơn đường đẳng nhiệt $0^\circ\text{C}$ để giảm nguy cơ chớp đánh; tránh vùng nhiều chớp và tiếng nổ lách tách/ồn tăng trong tai nghe; giảm tốc độ về giới hạn an toàn và tuân thủ chỉ dẫn kỹ thuật bay vào dông."
        )

    with tab5:
        st.markdown(
            "**1. Tích hợp dữ liệu đa tầng & chuẩn hóa thông số bay:**\n\n"
            "- Quy đổi trực tiếp chân mây, đỉnh mây giữa **feet (ft)** và **mét (m)**, tầm nhìn sang **km**, gió giữa **km/h** và **m/s**.\n\n"
            "**2. Cảnh báo trực quan & lọc nhóm thông số:**\n\n"
            "- Phân tách rõ từng ngày trên bảng ngang, làm nổi bật ngưỡng tầm nhìn thấp, chân mây thấp, dạng mây/đối lưu và gió giật."
        )

    with tab6:
        st.markdown(
            "**1. Hỗ trợ theo dõi & lập kế hoạch bay:**\n\n"
            "- Cung cấp cái nhìn tổng quan và chi tiết từng giờ cho 23 sân bay/khu vực bay trên cả nước.\n\n"
            "**2. Khả năng mở rộng:**\n\n"
            "- Có thể đối chiếu thêm với METAR/SYNOP và radar thời tiết thực tế để hiệu chỉnh sai số hệ thống theo từng trạm."
        )


@st.dialog("📚 LÝ THUYẾT KHÍ TƯỢNG KHÔNG QUÂN", width="large")
def show_model_presentation_modal() -> None:
    dynamic_tabs = load_presentation_tabs()

    if dynamic_tabs:
        st.markdown(
            f"💡 *Đang hiển thị **{len(dynamic_tabs)}** mục tài liệu được nạp tự động từ thư mục "
            f"`{PRESENTATION_DIR.name}/` (hỗ trợ `.md`, `.txt`, `.docx`).*"
        )
        image_mode = st.radio(
            "Kích thước ảnh",
            ["Ảnh gọn", "Ảnh lớn"],
            horizontal=True,
            key="presentation_image_size",
        )
        compact = image_mode == "Ảnh gọn"
        st.markdown(_document_image_styles(compact), unsafe_allow_html=True)
        query = st.text_input("Tìm tài liệu", placeholder="Tên hoặc nội dung").strip().casefold()
        matches = [(title, blocks) for title, blocks in dynamic_tabs if not query or query in title.casefold()
                   or any(query in block.casefold() for block in blocks if isinstance(block,str))]
        if not matches:
            st.info("Không tìm thấy tài liệu.")
            return
        selected = st.selectbox("Chọn tài liệu", range(len(matches)), format_func=lambda i: matches[i][0])
        _render_document_blocks(matches[selected][1], compact)
    else:
        st.markdown(
            f"💡 *Đang hiển thị bộ thuyết trình mặc định. Để tự động thay thế hoặc thêm các tab riêng, "
            f"hãy đặt file `.md`, `.txt` hoặc `.docx` vào thư mục `{PRESENTATION_DIR.name}/` cùng cấp với file Python chính.*"
        )
        _render_default_presentation_tabs()


