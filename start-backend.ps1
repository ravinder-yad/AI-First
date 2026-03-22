$python = "C:\Users\acer\AppData\Local\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe"
$backendDir = "C:\Users\acer\OneDrive\Desktop\Ai first\backend"

Set-Location $backendDir
& $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
