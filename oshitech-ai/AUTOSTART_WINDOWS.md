# Windows Auto-Start Guide (Task Scheduler — No Docker)

PC restart hone par `oshitech-ai` automatically chalu rakhne ke liye **Windows Task Scheduler GUI** use karo (official Windows method, zero antivirus warning):

1. `Win + R` dabao → `taskschd.msc` type karke **Enter** dabao.
2. Right side mein **`Create Basic Task...`** click karo.
3. **Name:** `OshitechAI` → **Next**.
4. **Trigger:** **`When I log on`** → **Next**.
5. **Action:** **`Start a program`** → **Next**.
6. **Program/script:**
   ```
   powershell.exe
   ```
7. **Add arguments:**
   ```
   -NoProfile -File "E:\Oshitech-Erp-Solution-main\oshitech-ai\start-ai.ps1" -Port 8200
   ```
8. **Start in:**
   ```
   E:\Oshitech-Erp-Solution-main\oshitech-ai
   ```
9. **Next → Finish**!

*(Tip: Agar task ko run karna ho to Task Scheduler list mein `OshitechAI` par right-click → **Run**. Aur jab band/hatana ho to right-click → **Delete**.)*

> **Note:** Agar PowerShell script block ho, to `Properties → Actions → Arguments` mein sirf `-ExecutionPolicy Bypass` add karne ki jagah `E:\Oshitech-Erp-Solution-main\fast-backend\venv\Scripts\uvicorn.exe` ko directly **Program/script** aur `app.main:app --host 127.0.0.1 --port 8200` ko **Arguments** mein daal dena — aur bhi clean!
