from pathlib import Path
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SAMPLE_TEXT = """
# 公开示例小说片段
## 第1章 意外来电
深夜十一点，旧手机忽然亮了一下。
林遥正准备关灯，屏幕上却跳出一条陌生短信：“如果你现在出门，就会看见一个改变命运的人。”
她皱了皱眉，以为是谁在恶作剧。
可楼下便利店的白色招牌，偏偏在这一刻闪了三下。
她披上外套，刚推开门，就看见雨幕里站着一个抱着纸箱的年轻男人。
男人抬起头，像是等了她很久：“你好，我是新来的邻居。你的名字，和我梦里的一样。”
""".strip()


def _resolve_target_dir() -> Path:
    configured = os.getenv("REFERENCE_SAMPLE_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path(__file__).resolve().parents[1] / "data" / "reference_novels" / "public_examples"


def download_sample_novel() -> None:
    """
    生成一个可公开分发的最小示例语料。
    该脚本不抓取站外内容，也不写入开发机绝对路径。
    """
    target_dir = _resolve_target_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    file_path = target_dir / "public_reference_sample.txt"
    file_path.write_text(SAMPLE_TEXT, encoding="utf-8")
    logger.info("Wrote public sample reference novel to %s", file_path)

if __name__ == "__main__":
    download_sample_novel()
