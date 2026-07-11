"""
Download Qwen3-0.6B from ModelScope into this project.

Run once:
    pip install modelscope -i https://pypi.tuna.tsinghua.edu.cn/simple
    python download_model_modelscope.py
"""

from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent
MODELSCOPE_CACHE_DIR = BASE_DIR / ".cache" / "modelscope"
LOCAL_MODEL_DIR = BASE_DIR / "models" / "Qwen3-0.6B"
MODELSCOPE_MODEL_ID = "Qwen/Qwen3-0.6B"


def main() -> None:
    os.environ.setdefault("MODELSCOPE_CACHE", str(MODELSCOPE_CACHE_DIR))
    MODELSCOPE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LOCAL_MODEL_DIR.mkdir(parents=True, exist_ok=True)

    try:
        from modelscope import snapshot_download
    except ImportError:
        print("缺少 modelscope，请先运行：")
        print("pip install modelscope -i https://pypi.tuna.tsinghua.edu.cn/simple")
        raise SystemExit(1)

    print(f"从 ModelScope 下载: {MODELSCOPE_MODEL_ID}")
    print(f"保存到: {LOCAL_MODEL_DIR}")

    snapshot_download(
        MODELSCOPE_MODEL_ID,
        local_dir=str(LOCAL_MODEL_DIR),
        cache_dir=str(MODELSCOPE_CACHE_DIR),
    )

    weights = list(LOCAL_MODEL_DIR.glob("*.safetensors")) + list(LOCAL_MODEL_DIR.glob("*.bin"))
    if not weights:
        print("下载命令结束，但未在本地模型目录发现权重文件，请检查下载日志。")
        raise SystemExit(2)

    print("模型下载完成，发现权重文件：")
    for weight in weights:
        size_gb = weight.stat().st_size / 1024 / 1024 / 1024
        print(f"- {weight.name}: {size_gb:.2f} GB")


if __name__ == "__main__":
    main()
