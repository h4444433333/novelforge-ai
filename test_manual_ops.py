import sys
from unittest.mock import MagicMock

# Mock dashscope
sys.modules["dashscope"] = MagicMock()
sys.modules["dashscope.Generation"] = MagicMock()
sys.modules["dashscope.TextEmbedding"] = MagicMock()

# Mock tenacity
mock_tenacity = MagicMock()
mock_tenacity.retry = lambda *args, **kwargs: lambda f: f
mock_tenacity.stop_after_attempt = MagicMock()
mock_tenacity.wait_exponential = MagicMock()
sys.modules["tenacity"] = mock_tenacity

# Mock duckduckgo_search
sys.modules["duckduckgo_search"] = MagicMock()

# Mock src.config
mock_config = MagicMock()
mock_config.settings = MagicMock()
mock_config.settings.DASHSCOPE_API_KEY = "fake_key"
sys.modules["src.config"] = mock_config

from src.scheduler import SchedulerEngine
from src.models import Chapter, ChapterState, Task

def test_scheduler_manual_ops():
    # Mock LLM in SchedulerEngine to avoid real calls
    mock_llm = MagicMock()
    mock_llm.get_embeddings.return_value = [0.1] * 1536
    
    scheduler = SchedulerEngine(llm=mock_llm)
    
    # Create a dummy chapter and task
    chapter = Chapter(novel_id="test_novel", title="Test Chapter", state=ChapterState.FAILED)
    scheduler.chapters[chapter.id] = chapter
    
    # Test Retry
    print("Testing Retry...")
    res = scheduler.retry_chapter(chapter.id)
    print(res)
    assert res['status'] == 'retried'
    # Check queue
    task = next((t for t in scheduler.state.queue if t.chapter_id == chapter.id), None)
    assert task is not None
    assert task.state == ChapterState.PENDING # Because it was FAILED
    
    # Test Rollback
    print("Testing Rollback...")
    res = scheduler.rollback_chapter(chapter.id, "drafting")
    print(res)
    assert res['status'] == 'rolled_back'
    task = next((t for t in scheduler.state.queue if t.chapter_id == chapter.id), None)
    assert task.state == ChapterState.DRAFTING
    
    # Test Recover
    print("Testing Recover...")
    res = scheduler.recover()
    print(res)
    assert res['status'] == 'recovery_initiated'

if __name__ == "__main__":
    test_scheduler_manual_ops()
