"""Responsive charts for independent forecasts; missing hours break lines."""
from datetime import timedelta
import plotly.graph_objects as go
from meteorology import parse_local_dt
from risk_summary import low_scenario

def charts(rows,wind_unit,cloud_unit):
    if not rows:return []
    by_time={parse_local_dt(r.forecast_time):r for r in rows}
    t=min(by_time);times=[]
    while t<=max(by_time):
        times.append(t);t+=timedelta(hours=1)
    def values(fn):return [fn(by_time[t]) if t in by_time else None for t in times]
    def d(r,key):return (r.physics_diagnostics or {}).get(key)
    def scale(x,f):return None if x is None else x*f
    def bound(r,key,i):
        v=d(r,key)
        return scale(v[i],cc) if v is not None else None
    wc=1/3.6 if wind_unit=="m/s" else 1
    cc=.3048 if cloud_unit=="m" else 1
    def fig(title,unit,series,thresholds=()):
        f=go.Figure()
        for name,fn,color,dash in series:
            f.add_trace(go.Scatter(x=times,y=values(fn),name=name,mode="lines",
                line=dict(color=color,dash=dash,width=2),connectgaps=False))
        for threshold,label in thresholds:
            f.add_hline(y=threshold,line_dash="dot",line_color="#dc633d",annotation_text=label)
        f.update_layout(title=title,yaxis_title=unit,height=320,
            margin=dict(l=10,r=12,t=55,b=30),hovermode="x unified",
            legend=dict(orientation="h",y=-.25),autosize=True)
        return f
    plots = [
        fig("Tầm nhìn · gốc và hiệu chỉnh","m",[
            ("DATA gốc",lambda r:r.visibility_raw,"#8e9aaa","dot"),
            ("Hiệu chỉnh",lambda r:r.visibility_m,"#26a5c9","solid"),
            *(([("Ước tính 2,5 m",lambda r:d(r,"v45_height").get("estimate_m") if d(r,"v45_height") else None,"#815bb5","dashdot")]) if any(d(r,"v45_height") for r in rows) else []),
            ("Nguy cơ giảm tầm nhìn",lambda r:low_scenario(r),"#e7a640","dash")],
            [(1000,"1 000 m"),(3000,"3 000 m")]),
        fig("Chân mây",cloud_unit,[
            ("Chân mây",lambda r:scale(r.estimated_cloud_base_ft,cc),"#26a5c9","solid"),
            ("Dải đáy · dưới",lambda r:bound(r,"cloud_base_band_ft",0),"#8e9aaa","dot"),
            ("Dải đáy · trên",lambda r:bound(r,"cloud_base_band_ft",1),"#8e9aaa","dot")],
            [(500*cc,f"{500*cc:.0f} {cloud_unit}"),(1000*cc,f"{1000*cc:.0f} {cloud_unit}")]),
        fig("Đỉnh mây",cloud_unit,[
            ("Đỉnh cao nhất",lambda r:scale(r.estimated_cloud_top_ft,cc),"#26a5c9","solid"),
            ("Đỉnh lớp thấp (nếu có)",lambda r:scale(d(r,"marine_low_top_ft"),cc),"#e7a640","dash"),
            ("Dải đỉnh · dưới",lambda r:bound(r,"cloud_top_band_ft",0),"#8e9aaa","dot"),
            ("Dải đỉnh · trên",lambda r:bound(r,"cloud_top_band_ft",1),"#8e9aaa","dot")]),
        fig("Gió 10 m",wind_unit,[
            ("NWP gốc",lambda r:scale(d(r,"wind_raw_kmh"),wc),"#8e9aaa","dot"),
            ("Hiệu chỉnh",lambda r:r.wind_speed_10m,"#26a5c9","solid"),
            ("Gió giật",lambda r:r.wind_gusts_10m,"#e7a640","dash")]),
        fig("Mưa · tích lũy giờ liền trước","mm",[("DATA gốc",lambda r:max(r.precipitation,r.rain,r.showers),"#26a5c9","solid")]),
        fig("Nhiệt độ và điểm sương","°C",[
            ("Nhiệt độ",lambda r:r.temperature_2m,"#e7a640","solid"),
            ("Điểm sương",lambda r:r.dew_point_2m,"#26a5c9","dash")]),
        fig("Chỉ số mưa / dông (chưa hiệu chuẩn)","điểm 0–100",[
            ("Mưa",lambda r:r.pop_calibrated,"#26a5c9","solid"),
            ("Dông",lambda r:r.thunder_probability,"#e7a640","solid")])
    ]


    if any((d(r,"v45_height") or {}).get("main_method") for r in rows):
        plots.append(fig("Chênh do độ cao · 2,5 m trừ mốc 10 m địa phương","m",[
            ("Chênh do độ cao",lambda r:(d(r,"v45_height") or {}).get("transfer_delta_m"),"#815bb5","solid")],[(0,"0 m")]))
    if any(d(r,"vis_p3000_pct") is not None for r in rows):
        probability=fig("Xác suất tầm nhìn thấp theo giờ · thử nghiệm","%",[
            ("Dưới 3.000 m",lambda r:d(r,"vis_p3000_pct"),"#007a88","solid"),
            ("Dưới 1.000 m",lambda r:d(r,"vis_p1000_pct"),"#c44922","dash")])
        probability.update_yaxes(rangemode="tozero",ticksuffix="%")
        probability.update_traces(hovertemplate="%{y:.2f}%")
        plots.append(probability)
    return plots
