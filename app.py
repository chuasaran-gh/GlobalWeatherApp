import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from datetime import datetime, timezone, timedelta

# --- ตั้งค่าหน้าเว็บ ---
st.set_page_config(page_title="Global Weather App", page_icon="🌤️", layout="wide")

# --- ฟังก์ชัน: แปลงเวลาท้องถิ่น ---
def get_local_time(timezone_offset):
    # timezone_offset คือวินาทีจาก UTC
    utc_now = datetime.now(timezone.utc)
    local_time = utc_now + timedelta(seconds=timezone_offset)
    return local_time.strftime('%H:%M น.')

# --- ฟังก์ชัน: กำหนดสี PM2.5 ---
def get_aqi_color(pm2_5):
    if pm2_5 <= 12: return "🟢 ดีมาก (Good)"
    elif pm2_5 <= 35.4: return "🟡 ปานกลาง (Moderate)"
    elif pm2_5 <= 55.4: return "🟠 เริ่มมีผลต่อสุขภาพ"
    elif pm2_5 <= 150.4: return "🔴 ไม่ดีต่อสุขภาพ (Unhealthy)"
    else: return "🟣 อันตราย (Hazardous)"

# --- ส่วนหัวของแอป ---
st.title("🌏 ระบบติดตามสภาพอากาศ & ฝุ่น PM2.5")
st.markdown("สร้างด้วย **Python + Streamlit** (Free Stack)")

# --- Sidebar: ช่องรับข้อมูล ---
with st.sidebar:
    st.header("ตั้งค่าการค้นหา")
    api_key = st.text_input("OpenWeatherMap API Key", type="password", help="ใส่ API Key ฟรีของคุณที่นี่")
    city = st.text_input("ชื่อเมือง (ภาษาอังกฤษ)", "Bangkok")
    search_btn = st.button("🔍 ค้นหา")

    st.info("💡 **Tips:** หากยังไม่มี API Key สามารถสมัครฟรีได้ที่ [OpenWeatherMap](https://openweathermap.org/)")

# --- ส่วนการทำงานหลัก ---
if search_btn:
    if not api_key:
        st.error("⚠️ กรุณาใส่ API Key ก่อนใช้งาน")
    elif not city:
        st.error("⚠️ กรุณาใส่ชื่อเมือง")
    else:
        try:
            with st.spinner('กำลังดึงข้อมูลสภาพอากาศ...'):
                # 1. ดึงข้อมูลปัจจุบัน (Current Weather)
                url_weather = f"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
                res_weather = requests.get(url_weather)
                if res_weather.status_code != 200:
                    st.error("❌ ไม่พบข้อมูลเมืองนี้ หรือ API Key ผิดพลาด")
                    st.stop()
                
                data_weather = res_weather.json()
                lat = data_weather['coord']['lat']
                lon = data_weather['coord']['lon']

                # 2. ดึงข้อมูลอื่น ๆ (พยากรณ์, มลพิษ)
                url_forecast = f"https://api.openweathermap.org/data/2.5/forecast?lat={lat}&lon={lon}&appid={api_key}&units=metric"
                url_air = f"https://api.openweathermap.org/data/2.5/air_pollution?lat={lat}&lon={lon}&appid={api_key}"
                
                # ลองดึงข้อมูล UV (OneCall) - *อาจใช้ไม่ได้กับ Free Tier บางประเภท*
                url_onecall = f"https://api.openweathermap.org/data/3.0/onecall?lat={lat}&lon={lon}&exclude=minutely,hourly,daily,alerts&appid={api_key}"

                data_forecast = requests.get(url_forecast).json()
                data_air = requests.get(url_air).json()
                
                uv_index = "N/A"
                try:
                    res_onecall = requests.get(url_onecall)
                    if res_onecall.status_code == 200:
                        uv_index = res_onecall.json()['current']['uvi']
                except:
                    pass

                # --- ส่วนแสดงผล (Display Logic) ---
                
                # 1. ข้อมูลหลัก (Main Metrics)
                col1, col2 = st.columns([1, 2])
                
                with col1:
                    st.metric(label="📍 สถานที่", value=f"{data_weather['name']}, {data_weather['sys']['country']}")
                    st.metric(label="🕒 เวลาท้องถิ่น", value=get_local_time(data_weather['timezone']))
                    st.image(f"https://openweathermap.org/img/wn/{data_weather['weather'][0]['icon']}@4x.png", width=100)
                    st.markdown(f"**{data_weather['weather'][0]['description'].title()}**")

                with col2:
                    c1, c2, c3 = st.columns(3)
                    c1.metric("อุณหภูมิ", f"{round(data_weather['main']['temp'])} °C", f"รู้สึกเหมือน {round(data_weather['main']['feels_like'])} °C")
                    c1.metric("ความชื้น", f"{data_weather['main']['humidity']} %")
                    
                    pm25 = data_air['list'][0]['components']['pm2_5']
                    c2.metric("PM2.5", f"{pm25} µg/m³")
                    c2.markdown(f"**สถานะ:** {get_aqi_color(pm25)}")
                    
                    c3.metric("ลม", f"{data_weather['wind']['speed']} m/s")
                    c3.metric("UV Index", f"{uv_index}")

                st.divider()

                # 2. แผนที่ (Map)
                st.subheader(f"🗺️ แผนที่เมือง {data_weather['name']}")
                map_data = pd.DataFrame({'lat': [lat], 'lon': [lon]})
                st.map(map_data, zoom=10)

                st.divider()

                # 3. กราฟพยากรณ์ (Forecast Chart)
                st.subheader("📈 แนวโน้มอุณหภูมิ 5 วันล่วงหน้า")
                
                # เตรียมข้อมูลสำหรับกราฟ
                forecast_list = []
                for item in data_forecast['list']:
                    # เอาเฉพาะข้อมูลทุกๆ 3 ชั่วโมง หรือเลือกเฉพาะบางเวลาได้
                    forecast_list.append({
                        "Date": datetime.fromtimestamp(item['dt']),
                        "Temperature (°C)": item['main']['temp'],
                        "Feels Like (°C)": item['main']['feels_like']
                    })
                
                df_forecast = pd.DataFrame(forecast_list)
                
                # สร้างกราฟด้วย Plotly
                fig = px.line(df_forecast, x='Date', y=['Temperature (°C)', 'Feels Like (°C)'], 
                              markers=True, title='พยากรณ์อุณหภูมิ',
                              color_discrete_map={"Temperature (°C)": "#000DFF", "Feels Like (°C)": "#6B73FF"})
                st.plotly_chart(fig, use_container_width=True)

        except Exception as e:
            st.error(f"เกิดข้อผิดพลาด: {e}")
else:
    st.info("👈 กรุณาใส่ API Key และกดปุ่มค้นหาที่แถบด้านซ้าย")