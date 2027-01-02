"""Readable fixed-hour comparison for all airports."""
from html import escape
import streamlit as st
from comparison import COLORS, RISK_COLUMN
from cloud_display import compact_cloud_cell

def color_legend(wind_unit,cloud_unit):
    def seq(numbers,factor):
        return [f"{v*factor:g}" for v in numbers]
    w=3.6 if wind_unit=="km/h" else 1
    c=.3048 if cloud_unit=="m" else 1
    ws=seq([5,10,15],w);gs=seq([8,13,20],w);cs=seq([2000,1000,500],c)
    st.markdown('<div class="network-legend">'+''.join(
        f'<span style="background:{bg};color:{fg}">{escape(label)}</span>' for _,(bg,fg,label) in COLORS.items())+'</div>',unsafe_allow_html=True)
    with st.expander("Bảng màu và ngưỡng đánh giá",expanded=False):
        st.markdown(f"""
| Yếu tố | Theo dõi (vàng) | Cảnh báo (cam) | Mức cao (đỏ) |
|---|---|---|---|
| Tầm nhìn và nguy cơ giảm tầm nhìn (m) | 3.000–<5.000 | 1.000–<3.000 | <1.000 |
| Chân mây và trần mây ({cloud_unit}) | {cs[1]}–<{cs[0]} | {cs[2]}–<{cs[1]} | <{cs[2]} |
| Gió ({wind_unit}) | {ws[0]}–<{ws[1]} | {ws[1]}–<{ws[2]} | ≥{ws[2]} |
| Gió giật ({wind_unit}) | {gs[0]}–<{gs[1]} | {gs[1]}–<{gs[2]} | ≥{gs[2]} |
| Dông (chỉ số) | 30–<50 | 50–<75 | ≥75 hoặc NWP báo dông |
| Mưa (mm/h) | 1–<5 | 5–<15 | ≥15 |
| Nhiệt độ (°C) | 0 < T ≤ 5 hoặc 35–<38 | −5 < T ≤ 0 hoặc 38–<40 | ≤−5 hoặc ≥40 |

Hiện tượng được tô màu theo tín hiệu sương mù, mưa, dông hoặc giáng thủy đóng băng; mức mưa phùn nhẹ không mặc nhiên là tầm nhìn thấp. Đỉnh mây không được phân mức chỉ bởi độ cao; chỉ tô theo tín hiệu đối lưu/dông đi kèm. Màu xám là thiếu dữ liệu hoặc không phân mức. Trần nội suy hoặc suy từ hồ sơ ẩm thưa hiển thị màu xám và không tham gia phân mức. Dấu ↺ chỉ hồ sơ kỳ trước đã hiệu chỉnh, không phân mức. Dấu ≈ chỉ độ cao nội suy. Dấu ~ chỉ ước tính theo lớp, không dùng để phân mức. Chân thấp nhất và đỉnh cao nhất là ước lượng; có thể thuộc hai lớp mây khác nhau.

**Ngưỡng sàng lọc nội bộ**, chưa được hiệu chuẩn xác suất và không phải các giới hạn cất/hạ cánh, tiêu chuẩn khai thác hay xác nhận an toàn.
""")

def render_table(records,columns):
    """Records: list of (airport, source-note, display-values, levels)."""
    if RISK_COLUMN in columns:
        columns=[c for c in columns if c!=RISK_COLUMN]
        columns.insert(columns.index("Tầm nhìn (m)")+1,RISK_COLUMN)
    if columns[-1].startswith("Trần mây ("):
        columns.insert(next(i for i,c in enumerate(columns) if c.startswith("Chân mây ("))+1,columns.pop())
    head='<tr><th scope="col">Sân bay</th><th scope="col">Mức theo dõi</th>'+''.join(f'<th scope="col">{escape(c)}</th>' for c in columns)+'<th scope="col">Bản DATA</th></tr>'
    body=[]
    for airport,note,values,levels in records:
        rank=max(levels.values(),default=-1)
        def cell(v,level,column=None):
            bg,fg,desc=COLORS[level]
            shown="—" if v is None else (f"{v:,}".replace(","," ") if isinstance(v,int) else f"{v:.1f}" if isinstance(v,float) else str(v))
            if column and column.startswith(("Chân mây (","Đỉnh mây (")):shown=compact_cloud_cell(v)
            return f'<td style="background:{bg};color:{fg}" title="{escape(desc)}">{escape(shown)}</td>'
        body.append(f'<tr><th scope="row">{escape(airport)}</th>'+cell(COLORS[rank][2],rank)+
                    ''.join(cell(values.get(c),levels.get(c,-1),c) for c in columns)+f'<td>{escape(note)}</td></tr>')
    st.markdown('''<style>
    .network-scroll{overflow:auto;max-height: min(740px,76vh);border:1px solid #cbd8e4;border-radius:11px;background:#fff}
    .network-scroll table{width:max-content;min-width:100%;border-spacing:0;border-collapse:separate;font-size:13px;line-height:1.35;color:#1d3348;font-variant-numeric:tabular-nums;margin:0}
    .network-scroll th,.network-scroll td{padding:10px 9px;white-space:nowrap;text-align:center;border-bottom:1px solid #dbe4ec;border-right:1px solid #e2e8f0}
    .network-scroll thead th{position:sticky;top:0;z-index:2;background:#173a59;color:white;font-weight:650}
    .network-scroll tbody th{position:sticky;left:0;z-index:1;background:#f1f6fa;color:#18384e;text-align:left}
    .network-scroll thead th:first-child{position:sticky;left:0;z-index:3}
    .network-legend{display:flex;flex-wrap:wrap;gap:6px}
    .network-legend span{font-size:12px;padding:6px 9px;border-radius:6px;font-weight:600}
    @media(max-width:600px){.network-scroll th,.network-scroll td{padding:9px 7px;font-size:12px}.network-scroll tbody th{max-width:125px;white-space:normal}}
    </style>'''+f'<div class="network-scroll" role="region" aria-label="Dự báo cùng giờ cho các sân bay đã chọn" tabindex="0"><table><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>',unsafe_allow_html=True)

