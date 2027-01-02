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
            "- Sử dụng API mô hình số trị độ phân giải cao **Open-Meteo**, dữ liệu gốc từ **ECMWF**, **GFS** và **ICON**. V4.9 chỉ dùng tầm nhìn IFS đã định danh, không phối trộn GFS; hồ sơ mây nguồn DATA có thể dùng GFS/IFS riêng.\n"
            "- Đọc DATA gốc 10 ngày, từng giờ: trường bề mặt, 850/700 hPa và hồ sơ độ phủ mây, cao độ địa thế vị, nhiệt độ và độ ẩm tại tối đa 16 mực áp suất khi có. Không đọc sản phẩm SANBAY.\n\n"
            "**2. Các biến bề mặt và hồ sơ áp suất được khai thác:**\n"
            "- *Nhiệt độ & Điểm sương:* Nhiệt độ không khí ở độ cao 2 mét (`temperature_2m`), nhiệt độ điểm sương (`dew_point_2m`).\n"
            "- *Hệ thống mây:* Lượng mây tổng cộng (`cloud_cover`), lượng mây tầng thấp, mây tầng trung và mây tầng cao.\n"
            "- *Động lực học & Đối lưu:* Năng lượng đối lưu khả dụng (`cape`), vận tốc chuyển động thẳng đứng tại mực 700hPa (`vertical_velocity_700hPa`).\n"
            "- *Độ ẩm tầng cao:* Độ ẩm tương đối tại mực 850hPa và 700hPa.\n"
            "- *Trường gió & Khí áp:* Tốc độ gió 10m, hướng gió, gió giật mạnh, áp suất khí quyển bề mặt, tầm nhìn xa và xác suất mưa."
        )

    with tab2:
        st.markdown(
            "**1. Chân mây và trần mây V4.12**\n\n"
            "Dùng mực ẩm trên địa hình lưới và độ che phủ từng lớp. Dấu ↺ chỉ ước tính từ hồ sơ gốc của kỳ trước 6–12 giờ tại cùng giờ dự báo. Hồ sơ mới được ưu tiên. Với chân mây, khi hai mực cách nhau trên 400 đến 800 m, xét biên ẩm 90%. Với Cu hoặc Sc/Cu ban ngày, chỉ xét thêm mực ngưng kết khi có xáo trộn và mực này nằm trong khoảng kẹp. Đỉnh mây kế thừa được kiểm tra với các giờ lân cận cùng tầng của kỳ trước. Dấu ~ chỉ ước tính thử nghiệm theo loại mây, độ dày, mực ngưng kết và biên lớp ẩm. Độ cao này không dùng để phân mức so sánh. Trần mây dựa trên ngưỡng che phủ mô hình 5/8. Khi lớp sát đất đã rất ẩm, xét thêm mưa, độ ẩm 850 và 700 hPa cùng nhiệt độ và điểm sương ICON. Ký hiệu ≈ chỉ nội suy. Với chân và đỉnh, ưu tiên hai mực kề nhau bao quanh ngưỡng độ phủ 20% trong hồ sơ DATA. Khi thiếu, xét khoảng trống 1–2 giờ trong cùng tầng mây ổn định. Trần chỉ nội suy một giờ. Không dùng thay quan trắc BKN/OVC.\n\n"
            "**2. Phương pháp tính độ cao Đỉnh mây:**\n\n"
            "- Tách đỉnh lớp thấp và đỉnh cao nhất. Dùng hồ sơ mây–độ cao từ DATA khi đủ mẫu liền nhau; lớp thấp có thể dùng kịch bản giới hạn bởi tầng khô 850/700 hPa. Một điểm có thể có nhiều lớp mây: độ cao đáy thấp nhất không phải đáy của mọi dạng mây. Không bỏ tên mây thấp chỉ vì hồ sơ lớp thấp chưa có biên đáy rõ. Không suy ra độ cao mây trung/cao từ tỷ lệ phủ. V3.8 dùng khoảng dựa trên bề dày điển hình của St, Sc, Cu fra/hum/med và LCL theo nhiệt ẩm; hồ sơ độ cao đáng tin được giữ trước tiên. Không cắt đỉnh Cu con, Cb, Ns theo ngưỡng cứng. Nếu chỉ biết giới hạn dưới, ghi ≥; dấu — nghĩa là chưa xác định. Khoảng kịch bản không phải khoảng tin cậy thống kê.\n\n"
            "**3. Hiệu chỉnh tầm nhìn:**\n\n"
            "- IFS cung cấp tầm nhìn ngang ở 10 m. Nhiệt độ và điểm sương ICON chỉ dùng để đối chiếu độ ẩm. Dự báo chính xét quá trình tan mù dưới mây thấp và giảm hiệu chỉnh trùng. Mức nguy cơ giảm tầm nhìn được tính bằng mét. Khi có bụi CAMS, mô hình xét độ ẩm, độ thông thoáng theo hướng gió và địa hình, độ cao lớp biên và nghịch nhiệt nếu đủ hồ sơ. Chỉ bổ sung phần suy giảm quang học chưa được giải thích. Không giới hạn tầm nhìn tối đa. Bụi là dự báo khu vực, không phải số đo tại sân bay.\n\n"
            "**4. Chỉ số mưa & nguy cơ dông:**\n\n"
            "- Giữ lượng mưa nguồn của giờ liền trước mốc; chỉ số 0–100 từ PoP gốc, lượng mưa và hỗ trợ ẩm, không phải xác suất đã hiệu chuẩn. Mây cao không làm tăng chỉ số. V3.8 dùng vùng độ cao điển hình theo tài liệu 01_10 LOẠI MÂY, với biên mềm theo WMO (không ép độ cao). Nhận dạng ứng viên Ci, Cc, Cs, Ac, As, Sc, St, Cu, Cb (V4.9 không tự gán Ns; chỉ ghi mây tầng mưa khi hồ sơ hỗ trợ) và Cu fra/hum/med/con từ đáy mây cuối cùng, độ dày lớp, nhiệt độ theo độ cao, độ ẩm, độ phát triển đối lưu và mưa. Lượng mây thấp/trung/cao theo tầng DATA: dưới 3 km, 3–8 km, từ 8 km (MSL); chân/đỉnh tính theo AGL. Mây trung hoặc mây phát triển thẳng đứng có thể vượt 6 km. Không cộng lớp ở tầng có lượng mây 0%; bất đồng nguồn làm đỉnh chưa rõ. Tên mây chỉ dạng mây có khả năng xuất hiện, không phải hình thái quan trắc; không chọn nhóm chiếm ưu thế."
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
            "**10 loại mây và 4 dạng Cu — ứng viên theo WMO**\n\n"
            "- **Mây cao:** Ci (Ti, dạng sợi); Cc (Ti tích, phần tử nhỏ); Cs (Ti tầng, màn mỏng). "
            "Tầng cao thường 6–18 km ở vùng nhiệt đới.\n"
            "- **Mây trung:** Ac (Cao tích, các cụm/phần tử); As (Cao tầng, màn mây); Ns (Vũ tầng, lớp dày thường có mưa liên tục). "
            "Tầng trung thường 2–8 km; As và Ns có thể kéo dài sang tầng khác.\n"
            "- **Mây thấp:** Sc (Tầng tích), St (Tầng), Cu (Tích), Cb (Vũ tích). Chân thường từ mặt đất đến 2 km; "
            "Cu/Cb có thể phát triển cao qua nhiều tầng.\n"
            "- **Cu fra:** Cumulus fractus, rách mảnh; **Cu hum:** humilis, phát triển đứng ít; "
            "**Cu med:** mediocris, phát triển đứng vừa phải; **Cu con:** congestus, phát triển đứng mạnh, có thể sinh mưa rào.\n\n"
            "Các độ cao trên là dải khí hậu khái quát, không phải độ cao tính cứng. "
            "Dấu ? trên bảng giờ là ứng viên từ NWP; không thay thế quan sát hình thái. "
            "Mây Cb liên quan dông và nguy cơ nghiêm trọng; thông tin ứng dụng chỉ dùng nghiên cứu, không làm nguồn duy nhất cho quyết định bay. "
            "Tham khảo tài liệu khí tượng hàng không và quy trình khai thác được phê duyệt.\n\n"
            "[WMO International Cloud Atlas](https://cloudatlas.wmo.int/en/some-useful-concepts-levels.html)"
        )

    with tab5:
        st.markdown(
            "**1. Tích hợp dữ liệu đa tầng & chuẩn hóa thông số bay:**\n\n"
            "- Tất cả độ cao chân mây, đỉnh mây và khoảng độ cao mây hiển thị bằng **mét (m)**; tầm nhìn bằng **m**; gió mặc định **m/s** (có thể đổi sang km/h).\n\n"
            "**2. Cảnh báo trực quan & lọc nhóm thông số:**\n\n"
            "- Phân tách rõ từng ngày trên bảng ngang, làm nổi bật ngưỡng tầm nhìn thấp, đáy mây thấp, dạng mây/đối lưu và gió giật."
        )

    with tab6:
        st.markdown(
            "**1. Hỗ trợ nghiên cứu và theo dõi thời tiết:**\n\n"
            "- Cung cấp cái nhìn tổng quan và chi tiết từng giờ cho 45 sân bay/điểm dự báo trên cả nước.\n\n"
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


