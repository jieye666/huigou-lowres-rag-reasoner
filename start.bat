@echo off
chcp 65001 >nul
echo ======================================================
echo   惠购 · 低资源语言检索增强推理与双轨幻觉抑制系统
echo   Track C: Low-Resource RAG + Calibration + A*/MCTS
echo ======================================================
echo.
if not exist "results\experiment_results.json" (
    echo [1/2] 首次运行：正在生成基准实验结果...
    python scripts\run_experiments.py
)
echo [启动] 浏览器打开 http://127.0.0.1:5050
start "" http://127.0.0.1:5050
python app.py
pause
