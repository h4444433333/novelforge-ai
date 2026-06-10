import sys
from loguru import logger
from src.llm import DashScopeLLM
from src.agents import PlannerAgent, WriterAgent, CriticAgent

def main():
    try:
        # 初始化 LLM
        # 确保已在环境变量中设置 DASHSCOPE_API_KEY，或在此处直接传入 api_key="..."
        llm = DashScopeLLM()
    except Exception as e:
        logger.error(f"LLM 初始化失败: {e}")
        logger.info("请检查 .env 文件中是否配置了 DASHSCOPE_API_KEY")
        return

    # 初始化 Agents
    planner = PlannerAgent(llm)
    writer = WriterAgent(llm)
    critic = CriticAgent(llm)

    topic = "人工智能在医疗领域的应用与挑战"
    logger.info(f"开始工作流，主题: {topic}")

    # 1. 规划阶段
    logger.info(">>> 正在生成大纲...")
    try:
        plan_result = planner.run({"topic": topic})
        outline = plan_result["outline"]
        logger.info(f"大纲已生成:\n{outline[:200]}...\n(省略部分内容)")
    except Exception as e:
        logger.error(f"规划阶段失败: {e}")
        return

    # 2. 写作阶段
    logger.info(">>> 正在撰写初稿...")
    try:
        write_result = writer.run({"topic": topic, "outline": outline})
        content = write_result["content"]
        logger.info(f"初稿已完成，长度: {len(content)} 字符")
    except Exception as e:
        logger.error(f"写作阶段失败: {e}")
        return

    # 3. 审查阶段
    logger.info(">>> 正在审查内容...")
    try:
        review_result = critic.run({"content": content})
        score = review_result["score"]
        feedback = review_result["feedback"]
        passed = review_result["passed"]
        
        logger.info(f"评分: {score}/10")
        logger.info(f"反馈意见: {feedback}")
        
        if passed:
            logger.success("文章通过审查！")
        else:
            logger.warning("文章未通过审查，建议根据反馈进行修改。")
            
    except Exception as e:
        logger.error(f"审查阶段失败: {e}")
        return

if __name__ == "__main__":
    main()
