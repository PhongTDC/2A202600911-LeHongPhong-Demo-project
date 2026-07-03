@echo off
echo ====================================================================
echo        KHOI DONG HE THONG QUAN LY TAI LIEU DAO TAO Y KHOA
echo                      BENH VIEN BACH MAI
echo ====================================================================
echo.
echo Dang khoi dong va mo trinh duyet...
echo Vui long giu cua so nay de duy tri hoat dong cua website.
echo.
start "" "http://localhost:8501"
streamlit run app.py --server.port 8501
pause
