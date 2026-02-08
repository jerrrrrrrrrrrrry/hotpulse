"""HotPulse — 热点脉搏 启动入口"""
import logging
import uvicorn

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

if __name__ == "__main__":
    from src.app import create_app
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=8080)
